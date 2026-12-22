"""A duel (duel.py): the lobby, hosting and joining (up to four in a game), names and
ship colours, then two players' Games flying with a pretend radio between them, and the
MULTIPLAYER pages through the real app. Proves the game's side; the radio itself was measured on two badges
(plans/MULTIPLAYER.md). Uses the game's own ship data, so it runs without Elite's files."""
import math, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
PARENT = os.path.dirname(REPO)
sys.path.insert(0, HERE)
sys.path.insert(0, PARENT)
import badge_stubs as bs

bs.install()
import ace_commander
from ace_commander import cockpit, duel, game, netplay, rules
COUNTDOWN = duel.COUNTDOWN
duel.COUNTDOWN = 0.0             # (no 3, 2, 1 here: build 184; tested on its own)
SHIPS = ace_commander.ace.SHIPS
DT = 0.04
fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (("  " + extra) if extra else ""))
    if not cond:
        fails.append(name)


class Air:
    """Packets between links; drop(msg) can lose some."""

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
            return bytearray(host), bytearray(msg)      # reused buffers, as the radio's
        return None, None


def flight(seed):
    random.seed(seed)
    g = game.Game(SHIPS)
    g.rules = rules.GameRules(False)
    return g


def player(g):
    return [o for o in g.objs if o.kind == "player"]


def lobby(duels, n=10):
    for _ in range(n):
        for d in duels:
            d.lobby_step(DT)


def ID(n):
    return bytes([2, 0, 0, 0, 0, n])


# ---- the lobby: everyone sees everyone, with names and colours
air = Air()
la, lb, lc = Link(air, ID(10)), Link(air, ID(11)), Link(air, ID(12))
da = duel.Duel(la, "Alice", 2)
db = duel.Duel(lb, "bob", 5)
dc = duel.Duel(lc, "CAROL", 0)
lobby([da, db, dc])
check("lobby: each sees the other two", [p.name for p in da.lobby()] == ["BOB", "CAROL"]
      and [p.name for p in db.lobby()] == ["ALICE", "CAROL"])
check("lobby: names in capitals, colours passed",
      next(p for p in db.lobby() if p.name == "ALICE").colour == 2
      and next(p for p in da.lobby() if p.name == "BOB").colour == 5)
check("lobby: no games to join yet", da.hosts() == [] and db.hosts() == [])

# ---- one hosts (free for all: room for four); the others see the game; one joins
da.host(duel.FFA)
lobby([da, db, dc])
check("host: B and C see A's game", [p.name for p in db.hosts()] == ["ALICE"]
      and [p.name for p in dc.hosts()] == ["ALICE"])
check("host: nobody joined yet; start does nothing", da.other is None and not da.start_game())
db.join(db.hosts()[0])
lobby([da, db, dc])
check("join: the host has B as its guest, with name and colour",
      da.other is not None and da.other.name == "BOB" and da.other.colour == 5)
check("join: B knows it is accepted", db.accepted())
check("join: room for more: C still sees the game, 2 of 4", [p.name for p in dc.hosts()] == ["ALICE"]
      and len(dc.hosts()[0].guests) == 1)
dc.join(dc.hosts()[0])
lobby([da, db, dc])
check("join: C is the second guest", [p.name for p in da.guests] == ["BOB", "CAROL"] and dc.accepted())
check("join: everyone sees who is in it, in order", [e[0] for e in db.party()] == ["ALICE", "BOB", "CAROL"]
      and [e[0] for e in dc.party()] == ["ALICE", "BOB", "CAROL"])
da.set_mode(duel.DUEL)              # build 167: a duel keeps the first guest only
lobby([da, db, dc])
check("mode: a duel keeps its first guest", [p.name for p in da.guests] == ["BOB"]
      and db.accepted() and not dc.accepted() and da.can_start()[0])
da.set_mode(duel.FFA)
lobby([da, db, dc])
check("mode: back to four, C is in again", [p.name for p in da.guests] == ["BOB", "CAROL"]
      and dc.accepted())
NX = duel.MAX_PLAYERS - 3              # guests still to come before it is full (build 238: 8)
extra = [duel.Duel(Link(air, ID(20 + i)), "X%d" % i, 1) for i in range(NX + 1)]
lobby([da, db, dc] + extra)
for x in extra[:NX]:
    x.join(x.hosts()[0])
    lobby([da, db, dc] + extra)
check("full: guests up to MAX_PLAYERS (%d); then nobody else sees it" % duel.MAX_PLAYERS,
      all(x.accepted() for x in extra[:NX]) and extra[NX].hosts() == []
      and len(da.guests) == duel.MAX_PLAYERS - 1)
extra[NX].join(next(p for p in extra[NX].lobby() if p.name == "ALICE"))     # tries anyway
lobby([da, db, dc] + extra)
check("full: one more is not taken", not extra[NX].accepted() and len(da.guests) == duel.MAX_PLAYERS - 1)
for d_ in extra:
    d_.leave()
dc.leave()
lobby([da, db, dc] + extra, 2)       # they say so
air.links = air.links[:3]
lobby([da, db, dc])
check("leave: C and the others back out: B alone is the guest", [p.name for p in da.guests] == ["BOB"]
      and not dc.accepted())
da.set_mode(duel.DUEL)
lobby([da, db, dc])

# ---- the host starts; START reaches the guest even when the first ones are lost
lost = [0]


def lose_two_starts(msg):
    if msg[2] == duel.START_PKT and lost[0] < 2:
        lost[0] += 1
        return True
    return False


air.drop = lose_two_starts
check("start: the host can start now", da.start_game() and da.go)
ga, gb = flight(1), flight(2)
ga.objs.append(game.Obj(ga.types["ASTEROID"], "rock", 0.0, 0.0, 500.0))
da.start(ga)
for _ in range(10):                 # the host flies; the guest is still on its page
    ga.step(DT, 0.0, 0.0, 0.0, False, False)
    da.flight_step(ga, DT)
    db.lobby_step(DT)
    if db.go:
        break
air.drop = lambda msg: False
check("start: a repeated START got through", db.go and lost[0] == 2)
db.start(gb)
check("start: host at START[0], guest at START[1]", da.slot == 0 and db.slot == 1)
check("start: the arena is empty and quiet", ga.objs == [] and ga.quiet and gb.quiet)
check("start: 'VS' the other's name", gb.msg == "VS ALICE", gb.msg)


def both(n, ctl_a=(0.0, 0.0, 0.0), ctl_b=(0.0, 0.0, 0.0)):
    """n frames: each Game steps (pitch, roll, throttle), then its duel."""
    for _ in range(n):
        ga.step(DT, ctl_a[0], ctl_a[1], ctl_a[2], False, False)
        gb.step(DT, ctl_b[0], ctl_b[1], ctl_b[2], False, False)
        da.flight_step(ga, DT)
        db.flight_step(gb, DT)
        dc.lobby_step(DT)


ga.reset()                          # both from their starts at once, for the checks below
both(5)
pa, pb = player(ga), player(gb)
check("flight: each sees one other ship", len(pa) == 1 and len(pb) == 1)
o = pa[0]
w = math.dist(ga.world_pose()[:3], gb.world_pose()[:3])
lag = (ga.speed + gb.speed) * game.SPEED_K * DT * 1.5   # B's pose left a frame ago
check("flight: A sees B dead ahead, as far as it is (a frame behind)", abs(o.x) < 1 and abs(o.y) < 1
      and abs(o.z - w) < lag + 1, "(%.1f, %.1f, %.1f) vs %.1f" % (o.x, o.y, o.z, w))
check("flight: B's nose towards A", o.m[8] < -0.999)
check("flight: B's ship in B's paint, with B's name", o.rgb == cockpit.ship_rgb(5) and o.label == "BOB")
check("flight: A's ship in A's paint for B", pb[0].rgb == cockpit.ship_rgb(2) and pb[0].label == "ALICE")
check("flight: the other ship isn't a 'ship' (AI, bomb, missiles leave it)", o.kind == "player")
check("flight: the lobby sees them flying", all(p.role == duel.FLYING for p in dc.lobby()
                                                if p.name in ("ALICE", "BOB")))

# A flies about, B goes straight at speed: they agree on the distance between them
both(150, ctl_a=(0.6, -0.4, 1.0), ctl_b=(0.0, 0.0, 1.0))
oa, ob = player(gb)[0], player(ga)[0]
d_ab = math.dist((0, 0, 0), (ob.x, ob.y, ob.z))
d_ba = math.dist((0, 0, 0), (oa.x, oa.y, oa.z))
d_w = math.dist(ga.world_pose()[:3], gb.world_pose()[:3])
step = gb.speed * game.SPEED_K * DT * 3
check("flying: both see the same distance", abs(d_ab - d_ba) < step + 2 and abs(d_ab - d_w) < step + 2,
      "A->B %.1f  B->A %.1f  world %.1f" % (d_ab, d_ba, d_w))
check("flying: no waves or rocks came", all(o.kind == "player" for o in ga.objs + gb.objs),
      str([o.kind for o in ga.objs]))

# between packets the ship moves on at its speed: half of B's poses lost, still in place
n = [0]


def every_other(msg):
    if msg[2] != netplay.POSE or msg[3] != 1:      # B's poses only (slot 1)
        return False
    n[0] += 1
    return n[0] % 2 == 0


air.drop = every_other
both(60, ctl_b=(0.0, 0.0, 1.0))
air.drop = lambda msg: False
ob = player(ga)[0]
d_ab = math.dist((0, 0, 0), (ob.x, ob.y, ob.z))
d_w = math.dist(ga.world_pose()[:3], gb.world_pose()[:3])
check("lossy: still where it should be", abs(d_ab - d_w) < gb.speed * game.SPEED_K * DT * 4 + 2,
      "seen %.1f  world %.1f" % (d_ab, d_w))

# a late (older) pose is ignored; a stranger's pose is ignored
old = bytearray(netplay.SIZE)
netplay.pack_pose(old, 1, (da.other.last_seq - 5) & 0xFFFF, (0.0, 0.0, 99999.0, duel.start_pose(1)[3]), 0)
la.inbox.append((lb.id, bytes(old)))
far = bytearray(netplay.SIZE)
netplay.pack_pose(far, 1, (da.other.last_seq + 5) & 0xFFFF, (0.0, 0.0, 99999.0, duel.start_pose(1)[3]), 0)
la.inbox.append((lc.id, bytes(far)))
both(1)
check("late pose and a stranger's pose ignored", da.other.pose is not None
      and abs(da.other.pose[2] - 99999.0) > 1)

# the link goes quiet: LINK LOST, the ship goes; it comes back: LINK BACK
air.drop = lambda msg: True
both(int(duel.LOST / DT) + 2)
check("silence: LINK LOST and the ship gone", ga.msg == "LINK LOST" and player(ga) == [],
      "%s %d" % (ga.msg, len(player(ga))))
air.drop = lambda msg: False
both(3)
check("back: LINK BACK and the ship again", ga.msg == "LINK BACK" and len(player(ga)) == 1, ga.msg)

# fly again (Game.reset) puts you back at your end
ga.reset()
both(2)
check("reset: back at the start", math.dist(ga.world_pose()[:3], (0, 0, -duel.START_Z)) < 50
      and len(player(ga)) == 1)

# stop: practice's game again, and back in the lobby
da.stop(ga)
check("stop: no anchor, not quiet, no other ship", ga.anchor is None and not ga.quiet and player(ga) == [])
check("stop: back in the lobby", da.role == duel.LOBBY and da.other is None and not da.flying)

# ---- leaving (Brian, 2026-11-25: when the host leaves, the game ends)


def pair(seed):
    """A started duel: (air, host Duel, host Game, guest Duel, guest Game)."""
    air_ = Air()
    h = duel.Duel(Link(air_, ID(30 + seed)), "HOSTA", 1)
    j = duel.Duel(Link(air_, ID(40 + seed)), "GUESTB", 4)
    h.host()
    lobby([h, j])
    j.join(j.hosts()[0])
    lobby([h, j])
    h.start_game()
    gh, gj = flight(seed), flight(seed + 1)
    h.start(gh)
    lobby([j], 2)
    j.start(gj)
    return air_, h, gh, j, gj


def fly2(h, gh, j, gj, n):
    for _ in range(n):
        for g_, d_ in ((gh, h), (gj, j)):
            if d_.flying:
                g_.step(DT, 0.0, 0.0, 0.0, False, False)
                d_.flight_step(g_, DT)
            else:
                d_.lobby_step(DT)


air_, h, gh, j, gj = pair(5)
fly2(h, gh, j, gj, 10)
check("leave: guest sees the host", len(player(gj)) == 1 and j.ended is None)
h.stop(gh)                          # the host goes to the title
j._hear()                           # the END, before any HELLO from the host's lobby
check("host leaves: the guest's game ends, HOST LEFT", j.ended == "HOST LEFT", str(j.ended))
j.stop(gj)
check("  the guest is back in the lobby, told why", j.role == duel.LOBBY and not j.flying
      and j.notice == "HOST LEFT" and gj.anchor is None)
lobby([j], int(duel.NOTICE_FOR / DT) + 2)
check("  the notice goes after a while", j.notice is None)

# every END lost: the host's lobby HELLO ends it anyway
air_, h, gh, j, gj = pair(7)
fly2(h, gh, j, gj, 10)
air_.drop = lambda msg: msg[2] == duel.END_PKT
h.stop(gh)
fly2(h, gh, j, gj, int(duel.HELLO_EVERY / DT) + 3)
check("ENDs lost: the host's HELLO from the lobby ends it", j.ended == "HOST LEFT", str(j.ended))

# the host goes silent (battery, window closed): HOST LOST after HOST_GONE
air_, h, gh, j, gj = pair(9)
fly2(h, gh, j, gj, 10)
air_.drop = lambda msg: True
for _ in range(int(duel.LOST / DT) + 3):
    gj.step(DT, 0.0, 0.0, 0.0, False, False)
    j.flight_step(gj, DT)
check("host silent 3 s: LINK LOST, the game goes on", gj.msg == "LINK LOST" and j.ended is None)
for _ in range(int((duel.GONE_END - duel.LOST) / DT) + 3):
    gj.step(DT, 0.0, 0.0, 0.0, False, False)
    j.flight_step(gj, DT)
check("host silent 10 s: HOST LOST, the game ends", j.ended == "HOST LOST", str(j.ended))

# the guest leaves: the host's game ends too (Brian)
air_, h, gh, j, gj = pair(11)
fly2(h, gh, j, gj, 10)
j.stop(gj)
h._hear()                           # the END
check("guest leaves: the host's game ends, GUESTB LEFT", h.ended == "GUESTB LEFT", str(h.ended))
h.stop(gh)
check("  the host is back in the lobby, told why", h.role == duel.LOBBY and not h.flying
      and h.notice == "GUESTB LEFT")

# the guest's ENDs lost: its lobby HELLO ends the host's game
air_, h, gh, j, gj = pair(13)
fly2(h, gh, j, gj, 10)
air_.drop = lambda msg: msg[2] == duel.END_PKT
j.stop(gj)
fly2(h, gh, j, gj, int(duel.HELLO_EVERY / DT) + 3)
check("guest's ENDs lost: its HELLO ends the host's game", h.ended == "GUESTB LEFT", str(h.ended))

# the guest goes silent: GUESTB LOST after GONE_END
air_, h, gh, j, gj = pair(15)
fly2(h, gh, j, gj, 10)
air_.drop = lambda msg: True
for _ in range(int(duel.GONE_END / DT) + 3):
    gh.step(DT, 0.0, 0.0, 0.0, False, False)
    h.flight_step(gh, DT)
check("guest silent 10 s: GUESTB LOST, the host's game ends", h.ended == "GUESTB LOST", str(h.ended))

# around the start, HELLOs from before START aren't taken for leaving
air_, h, gh, j, gj = pair(17)
fly2(h, gh, j, gj, int(1.5 / DT))
check("no false end around the start", h.ended is None and j.ended is None and h.flying and j.flying)

# ---- through the app: DUEL, the lobby, hosting, the other joins, start, back to the title
air2 = Air()
mine, theirs = Link(air2, ID(1)), Link(air2, ID(9))
a = ace_commander.AceCommander()
check("app: MULTIPLAYER on the title screen", "MULTIPLAYER" in a.choices())
a.platform.radio = lambda: mine
bs.choose(a, "MULTIPLAYER")
check("app: the lobby", a.mode == "duel" and a.duel is not None and a.duel.role == duel.LOBBY)
check("app: the commander's name goes to the others",
      a.duel.name == ace_commander.ace.cmdr_name(a.cmdr).upper()[:16])
od = duel.Duel(theirs, "ZED", 3)
for _ in range(10):
    od.lobby_step(DT)
    bs.tick(a)
check("app: sees ZED in the lobby", [p.name for p in a.duel.lobby()] == ["ZED"])
bs.tick(a, fresh=["CONFIRM"])           # HOST A GAME
check("app: hosting", a.duel.role == duel.HOST)
for _ in range(10):
    od.lobby_step(DT)
    bs.tick(a)
od.join(od.hosts()[0])
for _ in range(10):
    od.lobby_step(DT)
    bs.tick(a)
check("app: ZED joined", a.duel.other is not None and a.duel.other.name == "ZED" and od.accepted())
bs.tick(a, fresh=["CONFIRM"])           # start
bs.tick(a)
check("app: C starts the duel", a.mode == "flight" and a.dueling and a.game.quiet
      and a.game.anchor is not None)
for _ in range(5):
    od.lobby_step(DT)
check("app: ZED was told to start", od.go)
og = flight(3)
od.start(og)
for _ in range(10):
    og.step(DT, 0.0, 0.0, 0.0, False, False)
    od.flight_step(og, DT)
    bs.tick(a)
ps = player(a.game)
check("app: ZED's ship in the arena, in ZED's paint", len(ps) == 1 and ps[0].rgb == cockpit.ship_rgb(3))
bombs = a.game.bombs
a.game.ecm = True
a.game.ecm_t = 0.0
bs.tick(a, fresh=["B"])
check("app: B fires the ECM in a duel, not the energy bomb (Brian)", a.game.ecm_t > 0
      and a.game.bombs == bombs and a.game.msg == "ECM", "%s %.2f" % (a.game.msg, a.game.ecm_t))
# multiplayer: the ECM by hand (Brian: "auto makes the missiles pointless"), on R from a
# keyboard; E stays speed up (build 176: it was the ECM, so the CardputerZero lost speed up)
r = a.game.rules
check("multiplayer: manual ECM, but missiles lock by themselves", r.manual_ecm and not r.missile_lock_required)
a.game.ecm_t = 0.0
bs.tick(a, fresh=["KEY_R"])
check("multiplayer: R fires the ECM", a.game.ecm_t > 0)
v = a.game.speed
for _ in range(5):
    bs.tick(a, held=["KEY_E"])
check("multiplayer: E speeds up", a.game.speed > v, "%.1f -> %.1f" % (v, a.game.speed))
# the pause menu has RETURN TO LOBBY in a multiplayer game (Brian, build 177)
items = a._fitems_top()
check("pause menu: RETURN TO LOBBY, before QUIT TO TITLE",
      "RETURN TO LOBBY" in items and items.index("RETURN TO LOBBY") < items.index("QUIT TO TITLE"), str(items))
# Esc in flight (Brian, 2026-12-09: "the esc to exit to lobby does not work"): once asks,
# twice leaves for the lobby
bs.tick(a, fresh=["KEY_ESCAPE"])
check("multiplayer: one Esc asks (ESC AGAIN: LOBBY), still flying",
      a.dueling and a.game.msg == ace_commander.ace.ESC_LOBBY and not a.paused,
      "%s %s" % (a.game.msg, a.paused))
check("multiplayer: no escape pod on Esc", not a.game.over)
bs.tick(a, fresh=["KEY_ESCAPE"])     # (the second: the same as the menu's RETURN TO LOBBY,
bs.tick(a)                          # ace._to_lobby)
check("Esc twice: in the lobby, not flying, not paused",
      a.mode == "duel" and not a.dueling and not a.paused and a.duel.role == duel.LOBBY)
for _ in range(5):
    od.flight_step(og, DT)
check("... and the other player is told we left", od.ended is not None, str(od.ended))
check("... no RETURN TO LOBBY outside a multiplayer game", "RETURN TO LOBBY" not in a._fitems_top())
a._to_title()
bs.tick(a)
check("app: to the title ends the duel", not a.dueling and not a.game.quiet and a.game.anchor is None)
bs.choose(a, "COMBAT PRACTICE")
check("app: practice after a duel has its waves", a.mode == "flight" and not a.dueling
      and not a.game.quiet)

# ---- the joining side through the app
air3 = Air()
mine3, host3 = Link(air3, ID(2)), Link(air3, ID(8))
b = ace_commander.AceCommander()
b.platform.radio = lambda: mine3
bs.choose(b, "MULTIPLAYER")
hd = duel.Duel(host3, "HAL", 1)
hd.host()
for _ in range(10):
    hd.lobby_step(DT)
    bs.tick(b)
bs.tick(b, fresh=["JOYDOWN"])           # down to JOIN HAL
check("app join: JOIN HAL is the second line", b.d_sel == 1 and b.duel.hosts()[0].name == "HAL")
bs.tick(b, fresh=["CONFIRM"])
for _ in range(10):
    hd.lobby_step(DT)
    bs.tick(b)
check("app join: accepted by HAL", b.duel.role == duel.JOIN and b.duel.accepted() and hd.other is not None)
hd.start_game()
for _ in range(3):
    bs.tick(b)
check("app join: HAL's START flies the guest from START[1]", b.mode == "flight" and b.dueling
      and b.duel.slot == 1 and math.dist(b.game.world_pose()[:3], (0, 0, duel.START_Z)) < 50)
hg = flight(6)
hd.start(hg)
for _ in range(5):
    hg.step(DT, 0.0, 0.0, 0.0, False, False)
    hd.flight_step(hg, DT)
    bs.tick(b)
hd.stop(hg)                             # HAL leaves
for _ in range(3):
    bs.tick(b)
c = bs.CountCtx()
b.draw(c)
check("app join: HAL leaves, the guest is back in the lobby saying so",
      b.mode == "duel" and not b.dueling and b.duel.role == duel.LOBBY
      and "HOST LEFT" in [t[0] for t in c.texts], str([t[0] for t in c.texts]))

# ---- practice's HARDCORE doesn't reach multiplayer (build 176: armed missiles needed T)
h = ace_commander.AceCommander()
h.p_hardcore = True
h.game = None
h._start_flight(False, duel=True)
check("a multiplayer flight with practice HARDCORE on: standard rules",
      not h.game.rules.hardcore and not h.game.rules.missile_lock_required)
h.game = None
h._start_flight(False)
check("... while practice itself keeps its HARDCORE", h.game.rules.hardcore)

# ---- B opens NETWORK INFO from the lobby, and B closes it (Brian: a button for it)
bs.tick(b, fresh=["B"])
check("lobby: B opens NETWORK INFO", b.d_info)
bs.tick(b, fresh=["B"])
check("NETWORK INFO: B closes it", not b.d_info and b.mode == "duel")
c = bs.CountCtx()
b.draw(c)
check("lobby hints name B", "C: choose  B: network  F: back" in [t[0] for t in c.texts])

# ---- NETWORK INFO (Brian, 2026-11-28): the lobby's last line; the link's own lines,
# who is heard; on a badge on Wi-Fi C leaves it
c = bs.CountCtx()
b.draw(c)
check("lobby: NETWORK INFO is its last line", "NETWORK INFO" in [t[0] for t in c.texts],
      str([t[0] for t in c.texts]))
left = []
mine3.net_info = lambda: [("LINK: TEST", "ok"), ("CHANNEL: 6", "")]
mine3.can_leave_wifi = lambda: not left
mine3.leave_wifi = lambda: left.append(1)
for _ in range(6):
    if b.d_info:
        break
    bs.tick(b, fresh=["JOYUP"])         # up from HOST A GAME goes round to NETWORK INFO
    if not b.d_info:
        bs.tick(b, fresh=["CONFIRM"])
check("lobby: C on NETWORK INFO opens it", b.d_info and b.duel.role == duel.LOBBY)
c = bs.CountCtx()
b.draw(c)
got = [t[0] for t in c.texts]
check("NETWORK INFO: the link's lines, who is heard, C to leave Wi-Fi",
      "LINK: TEST" in got and "CHANNEL: 6" in got and any(t.startswith("HEARD: HAL") for t in got)
      and any("LEAVE WI-FI" in t for t in got), str(got))
bs.tick(b, fresh=["CONFIRM"])
c = bs.CountCtx()
b.draw(c)
check("NETWORK INFO: C left Wi-Fi, and isn't offered again",
      left == [1] and not any("LEAVE WI-FI" in t[0] for t in c.texts))
bs.tick(b, fresh=["CANCEL"])
check("NETWORK INFO: F back to the lobby", not b.d_info and b.mode == "duel")
# UPDATE REQUIRED: players on another version (the link's version_issues)
b.d_info = False
mine3.version_issues = lambda: (2, 0)
c = bs.CountCtx()
b.draw(c)
check("lobby: UPDATE REQUIRED: 2 PLAYERS", "UPDATE REQUIRED: 2 PLAYERS" in [t[0] for t in c.texts],
      str([t[0] for t in c.texts]))
mine3.version_issues = lambda: (0, 1)
b.d_info = True
b.d_info_lines = None
c = bs.CountCtx()
b.draw(c)
check("NETWORK INFO: a newer game about: UPDATE REQUIRED: THIS ONE",
      "UPDATE REQUIRED: THIS ONE" in [t[0] for t in c.texts], str([t[0] for t in c.texts]))
mine3.version_issues = lambda: (0, 0)
c = bs.CountCtx()
b.draw(c)
check("no mismatch: no UPDATE line", not any("UPDATE" in t[0] for t in c.texts))
del mine3.version_issues
b.d_info = False
del mine3.net_info
b.d_info = True
b.d_info_lines = None
c = bs.CountCtx()
b.draw(c)
check("NETWORK INFO: a link without net_info says LINK: ?", "LINK: ?" in [t[0] for t in c.texts])
b.d_info = False


# ---- the host's links, switched in the lobby (the Pi's BADGES / NETWORK, Brian 2026-12-01)
class Radio:
    """A switchable radio as the Pi's links_pi.Links: rows(), toggle(i), called to open."""

    def __init__(self):
        self.on = [False, True]
        self.opened, self.closed, self.fail = [], [], False

    def rows(self):
        return [("BADGES", self.on[0]), ("NETWORK", self.on[1])]

    def toggle(self, i):
        if self.on[i] and sum(self.on) == 1:
            return False
        self.on[i] = not self.on[i]
        return True

    def __call__(self):
        if self.fail and self.on[0]:
            raise OSError("no link found")
        lk = Link(Air(), ID(20 + len(self.opened)))
        lk.close = lambda lk=lk: self.closed.append(lk)
        self.opened.append(tuple(self.on))
        return lk


r = Radio()
e = ace_commander.AceCommander()
e.platform.radio = r
bs.choose(e, "MULTIPLAYER")
c = bs.CountCtx()
e.draw(c)
got = [t[0] for t in c.texts]
check("links: BADGES: OFF and NETWORK: ON lines in the lobby",
      any("BADGES: OFF" in t for t in got) and any("NETWORK: ON" in t for t in got), str(got))
bs.tick(e, fresh=["JOYDOWN"])           # HOST A GAME -> PLAYER
bs.tick(e, fresh=["JOYDOWN"])           # -> BADGES
check("links: BADGES is the line after PLAYER", e.d_sel == 2)
first = e.duel.link
bs.tick(e, fresh=["CONFIRM"])
check("links: C turns BADGES on: the old link closed, both opened (relayed)",
      r.on == [True, True] and r.closed == [first] and r.opened[-1] == (True, True)
      and e.duel.role == duel.LOBBY and e.duel.link is not first)
bs.tick(e, fresh=["JOYDOWN"])           # NETWORK
bs.tick(e, fresh=["JOYRIGHT"])
check("links: right turns NETWORK off", r.on == [True, False] and r.opened[-1] == (True, False))
bs.tick(e, fresh=["JOYUP"])
bs.tick(e, fresh=["CONFIRM"])
c = bs.CountCtx()
e.draw(c)
check("links: the last link on stays on, and the lobby says so",
      r.on == [True, False] and "ONE LINK MUST STAY ON" in [t[0] for t in c.texts])
bs.tick(e, fresh=["JOYDOWN"])
bs.tick(e, fresh=["CONFIRM"])           # NETWORK back on
bs.tick(e, fresh=["JOYUP"])
bs.tick(e, fresh=["CONFIRM"])           # BADGES off
r.fail = True
bs.tick(e, fresh=["CONFIRM"])           # BADGES on: no link badge plugged in
c = bs.CountCtx()
e.draw(c)
check("links: no link badge: BADGES goes back off, the lobby says why, still in the lobby",
      r.on == [False, True] and e.duel is not None and e.duel.role == duel.LOBBY
      and "NO LINK FOUND" in [t[0] for t in c.texts], str([t[0] for t in c.texts]))
check("links: none on the badge (a plain radio has no rows)", b._link_rows() == [])

# ---- PLAYER and PARTY MODE (Brian, build 182) ----------------------------------------------
from ace_commander import cockpit as cockpit_
air5 = Air()
mine5, other5 = Link(air5, ID(30)), Link(air5, ID(31))
f = ace_commander.AceCommander()
f.platform.radio = lambda: mine5
f.party = False
bs.choose(f, "MULTIPLAYER")
check("player: party off: straight to the lobby, as the commander", f.mode == "duel"
      and f.duel.name == ace_commander.ace.cmdr_name(f.cmdr).upper())
c = bs.CountCtx()
f.draw(c)
check("player: a PLAYER line in the lobby", any(t[0].startswith("PLAYER: ") for t in c.texts))
bs.tick(f, fresh=["JOYDOWN"])
bs.tick(f, fresh=["CONFIRM"])
check("player: C on it opens the PLAYER page", f.mode == "player")
bs.tick(f, fresh=["JOYDOWN"])           # SHIP (its type, build 240)
bs.tick(f, fresh=["JOYRIGHT"])          # -> COBRA MK I
ship_now = f.mp_ship
bs.tick(f, fresh=["JOYDOWN"])           # COLOUR
bs.tick(f, fresh=["JOYRIGHT"])
bs.tick(f, fresh=["JOYDOWN"])           # LASER
bs.tick(f, fresh=["JOYRIGHT"])          # STANDARD -> RED
bs.tick(f, fresh=["JOYRIGHT"])          # -> ORANGE
col = f.mp_colour
bs.tick(f, fresh=["CANCEL"])
check("player: F back to the lobby with the new colours, sent", f.mode == "duel"
      and f.duel.colour == col and col in cockpit_.RAINBOW and f.duel.laser == 3,
      "%d %d" % (f.duel.colour, f.duel.laser))
hd5 = duel.Duel(other5, "HAL", 1)
for _ in range(6):
    hd5.lobby_step(DT)
    bs.tick(f)
heard = [p for p in hd5.players.values()]
check("player: the others hear the laser colour (HELLO)", heard and heard[0].laser == 3
      and heard[0].colour == col)
check("player: SHIP picks the ship (build 240), and the others hear it", ship_now == 1
      and f.duel.ship_i == 1 and heard and heard[0].ship_i == 1, "%d %d" % (ship_now, f.duel.ship_i))
# PARTY on the HOSTING page (build 183): the host is asked, then each guest on joining,
# and everyone again after GAME OVER
f.duel.host(duel.FFA)
f.d_row = f._host_rows(f.duel).index("party")
f.mp_name = None                        # (never named here)
bs.tick(f, fresh=["JOYRIGHT"])
check("party: PARTY on the HOSTING page: on, the host is asked, fresh", f.duel.party_on
      and f.mode == "player" and f.mp_name == "" and f.mp_colour == cockpit_.RAINBOW[0]
      and f.mp_laser == duel.LASER_STANDARD)
seen = set()
f.pl_sel = 2
for _ in range(9):
    bs.tick(f, fresh=["JOYRIGHT"])
    seen.add(f.mp_colour)
check("party: ship colours: the rainbow plus white", seen == set(cockpit_.RAINBOW)
      and [cockpit_.SHIP_COLOURS[i][0] for i in cockpit_.RAINBOW]
      == ["RED", "ORANGE", "YELLOW", "GREEN", "BLUE", "INDIGO", "VIOLET", "WHITE"])
f._mp_named("ZED")
f.pl_sel = 4
bs.tick(f, fresh=["CONFIRM"])
check("party: DONE: back to HOSTING, as ZED", f.mode == "duel" and f.duel.role == duel.HOST
      and f.duel.name == "ZED")
f.mp_colour, f.mp_laser = cockpit_.RAINBOW[2], cockpit_.RAINBOW[3]
f._party_next()                         # GAME OVER: asked again (build 279, Brian: the name
check("party: asked again with the name and colours kept", f.mode == "player" and f.mp_name == "ZED"
      and f.mp_colour == cockpit_.RAINBOW[2] and f.mp_laser == cockpit_.RAINBOW[3])     # stays)
f.pl_sel = 4
bs.tick(f, fresh=["CONFIRM"])
check("party: DONE again: still ZED", f.mode == "duel" and f.duel.name == "ZED")
check("party: no PARTY MODE in Options any more", not any(i.startswith("PARTY") for i in f._settings(True)))
# a guest joining ZED's party is asked
air6 = Air()
g6 = ace_commander.AceCommander()
mine6 = Link(air6, ID(40))
g6.platform.radio = lambda: mine6
f.duel.link = Link(air6, ID(41))
bs.choose(g6, "MULTIPLAYER")
for _ in range(8):
    f.duel.lobby_step(DT)
    bs.tick(g6)
bs.tick(g6, fresh=["JOYDOWN"])          # JOIN ZED
bs.tick(g6, fresh=["CONFIRM"])
for _ in range(10):
    f.duel.lobby_step(DT)
    bs.tick(g6)
check("party: the guest joining a party is asked who they are", g6.mode == "player"
      and g6.duel.role == duel.JOIN and g6.mp_name == "", "%s %s" % (g6.mode, g6.mp_name))
g6._mp_named("YAN")
g6.pl_sel = 4                 # DONE (build 240: SHIP, then COLOUR)
bs.tick(g6, fresh=["CONFIRM"])
for _ in range(8):
    f.duel.lobby_step(DT)
    bs.tick(g6)
check("party: asked once, then waiting; the host sees YAN", g6.mode == "duel"
      and any(p.name == "YAN" for p in f.duel.guests))

# ---- between rounds F leaves for the lobby, as the result screen's hint says (build 251,
# Brian: "in between rounds f not returning to lobby"; F was speed up there, and destroyed
# it went to the title)
def joined(seed):
    air = Air()
    mine, host = Link(air, ID(2)), Link(air, ID(8))
    app = ace_commander.AceCommander()
    app.platform.radio = lambda: mine
    bs.choose(app, "MULTIPLAYER")
    h = duel.Duel(host, "HAL", 1)
    h.host()
    for _ in range(10):
        h.lobby_step(DT)
        bs.tick(app)
    bs.tick(app, fresh=["JOYDOWN"])
    bs.tick(app, fresh=["CONFIRM"])
    for _ in range(10):
        h.lobby_step(DT)
        bs.tick(app)
    h.start_game()
    for _ in range(3):
        bs.tick(app)
    return app, h


app, h = joined(8)
check("between rounds: flying a duel", app.mode == "flight" and app.dueling)
bs.tick(app, fresh=["F"])
check("... in a round F doesn't leave (it is speed up)", app.dueling and app.mode == "flight")
app.duel.result, app.duel.result_t = 11, duel.RESULT_FOR
check("... the round's result says F: leave game", "F: leave game" in
      [t[0] for t in app.duel._result_lines(ace_commander.cockpit)] and app.duel.f_leaves())
bs.tick(app, fresh=["F"])
bs.tick(app)
check("... F there: in the lobby", app.mode == "duel" and not app.dueling
      and app.duel.role == duel.LOBBY, "%s %s" % (app.mode, app.dueling))
app, h = joined(9)
app.game.over = True
bs.tick(app, fresh=["F"])
bs.tick(app)
check("destroyed, F (F: leave game): the lobby, not the title", app.mode == "duel"
      and not app.dueling and app.duel.role == duel.LOBBY, app.mode)

print()
if fails:
    print("%d FAILED: %s" % (len(fails), ", ".join(fails)))
    sys.exit(1)
print("ALL DUEL TESTS PASSED")
