"""A server's waiting room and going back into its game (build 265): players who ask to join
while a server's game is on wait and are its next lobby's first guests; a player who leaves the
game part-way waits there too and may go back in, unless it was out of the match. Runs on a PC
only, two to four Duels over a fake air."""
import math, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(REPO))
import badge_stubs as bs

bs.install()
import ace_commander
from ace_commander import duel, game, rules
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




def step_lobby(ds, n=10):
    for _ in range(n):
        for d_ in ds:
            d_.lobby_step(DT)


def fly(ds, gs, n):
    for _ in range(n):
        for d_, g_ in zip(ds, gs):
            if g_ is not None and d_.flying:
                g_.step(DT, 0.0, 0.0, -1.0, False, False)
                d_.flight_step(g_, DT)
            else:
                d_.lobby_step(DT)


def start_if_go(ds, gs):
    for i, d_ in enumerate(ds):
        if d_.go and not d_.flying:
            gs[i] = flight(50 + i)
            d_.start(gs[i])


air = Air()
srv = duel.Duel(Link(air, bytes([2, 0, 0, 0, 1, 1])), "SERVER", 1)
srv.is_server = True
srv.host(duel.FFA)
pl = [duel.Duel(Link(air, bytes([2, 0, 0, 0, 1, i + 2])), "P%d" % i, i + 2) for i in range(3)]
late = duel.Duel(Link(air, bytes([2, 0, 0, 0, 1, 9])), "LATE", 6)
ds = [srv] + pl + [late]
step_lobby(ds)
for d_ in pl:
    d_.join([h for h in d_.hosts() if h.id == srv.link.id][0])
    step_lobby(ds)
check("lobby: three guests", len(srv.guests) == 3, len(srv.guests))
assert srv.start_game()
gs = [flight(40)] + [None] * 4
srv.start(gs[0])
step_lobby(ds[1:], 3)
start_if_go(ds, gs)
check("the game on: three players flying", all(d_.flying for d_ in pl))
fly(ds, gs, int(1.5 / DT))

# someone new: the server's game is listed, joining it is its waiting room
hs = late.hosts()
sh = [h for h in hs if h.id == srv.link.id]
check("265: a server with a game on is listed to join", len(sh) == 1 and duel.in_game_server(sh[0]))
late.join(sh[0])
fly(ds, gs, int(1.5 / DT))
check("265: joined while it is on: the waiting room", late.waiting_room() and not late.accepted())
check("265: the server keeps it waiting", srv.waiting == [srv.players[late.link.id]], srv.waiting)
check("265: not in the game we never played: no REJOIN", not late.can_rejoin())

# a player leaves part-way (Esc twice): the server's waiting room, and C goes back in
q = pl[1]
qslot = q.slot
q.stop(gs[2])
gs[2] = None
check("265: left part-way: back to the server, its waiting room", q.waiting_room() and q.host_p.id == srv.link.id)
fly(ds, gs, int(1.5 / DT))
check("265: the others took it out", qslot not in srv.roster and qslot not in pl[0].roster)
check("265: it may go back in", q.can_rejoin())
sc = list(srv.scores)
sc[qslot] = 2                       # its kills before it left, on the server
srv._set_state(srv.match, srv.result, srv.mtime, sc, srv.team, srv.carrier, srv.hp)
q.rejoin()
check("265: asking (REJOIN): no second ask", q.rejoining and not q.can_rejoin())
for _ in range(int(1.5 / DT)):
    fly(ds, gs, 1)
    start_if_go(ds, gs)
check("265: back in: flying again, its old slot", q.flying and q.slot == qslot, (q.flying, q.slot))
fly(ds, gs, int(1.0 / DT))
check("265: back in with the server's score, not a fresh 0", q.scores[qslot] == 2, q.scores)
check("265: the server has it back", srv.roster.get(qslot) is srv.players[q.link.id])
fly(ds, gs, int(2.0 / DT))
check("265: the other players have it back", pl[0].roster.get(qslot) is not None and pl[2].roster.get(qslot) is not None)
check("265: the new player still waits", late.waiting_room() and srv.waiting and srv.waiting[0].id == late.link.id)

# disqualified (out of the match), then left: no way back
r = pl[2]
rslot = r.slot
r.dq.add(rslot)
srv.dq.add(rslot)
r.stop(gs[3])
gs[3] = None
fly(ds, gs, int(1.5 / DT))
check("265: left while disqualified: the waiting room, but no REJOIN", r.waiting_room() and not r.can_rejoin())
r.rejoining = True                   # (and if it asked anyway, the server says no)
r.hello_t = 0.0
for _ in range(int(1.5 / DT)):
    fly(ds, gs, 1)
    start_if_go(ds, gs)
check("265: the server won't let a disqualified player back in", not r.flying and rslot not in srv.roster)

# the game ends: the waiting room first in the server's lobby
srv.stop(gs[0])
srv.host(duel.FFA)
check("265: the next lobby: the waiting room's first", srv.guests and srv.guests[0].id == late.link.id,
      [p.name for p in srv.guests])
step_lobby(ds, 10)
check("265: the new player is in the next game's lobby", late.accepted())

# not a server: a player-hosted game isn't listed while it's on
air2 = Air()
h2 = duel.Duel(Link(air2, bytes([2, 0, 0, 0, 2, 1])), "HOST", 1)
g2 = duel.Duel(Link(air2, bytes([2, 0, 0, 0, 2, 2])), "GUEST", 2)
o2 = duel.Duel(Link(air2, bytes([2, 0, 0, 0, 2, 3])), "OTHER", 3)
h2.host(duel.FFA)
step_lobby([h2, g2, o2])
g2.join(g2.hosts()[0])
step_lobby([h2, g2, o2])
assert h2.start_game()
hg = [flight(60), None, None]
h2.start(hg[0])
step_lobby([g2], 3)
start_if_go([h2, g2, o2], hg)
fly([h2, g2, o2], hg, int(1.5 / DT))
check("265: a player's game on isn't listed (waiting rooms are a server's)", o2.hosts() == [])
g2.stop(hg[1])
check("265: leaving a player's game (no party): the lobby as before", g2.role == duel.LOBBY)

print("ALL WAITING ROOM TESTS PASSED" if not fails else "%d FAILED: %s" % (len(fails), ", ".join(fails)))
sys.exit(1 if fails else 0)
