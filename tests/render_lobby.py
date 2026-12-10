"""Render the multiplayer lobbies with eight players (build 238): two columns, a device tag
each, to tests/shots/lobby_*.png.

  lobby_host_ffa.png     the badge hosting FREE FOR ALL, seven guests on mixed devices
  lobby_host_teams.png   the same in TEAMS (one team a column)
  lobby_joined.png       a guest's page
  player_page.png        the PLAYER page (build 240: SHIP its type)
  practice_page.png      combat practice's page with SHIP (build 240)
  ship_picker.png        the ship picker (build 240), and ship_picker_wide.png

python3 tests/render_lobby.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(REPO))
import badge_stubs as bs
from badge_stubs import PilCtx

bs.install()
import ace_commander
from ace_commander import duel

OUT = os.path.join(HERE, "shots")
os.makedirs(OUT, exist_ok=True)
DT = 1 / 30.0
NAMES = ("BEN", "CATHERINE", "DAN", "EVE", "FRANKIE", "GUS", "HAL")
DEVS = (duel.DEV_RP2350, duel.DEV_PC, duel.DEV_FAST, duel.DEV_ZERO, duel.DEV_BADGE,
        duel.DEV_FAST, duel.DEV_BADGE)


class Air:
    def __init__(self):
        self.links = []


class Link:
    def __init__(self, air, ident):
        self.air, self.id, self.inbox = air, ident, []
        air.links.append(self)

    def send(self, msg):
        for l in self.air.links:
            if l is not self:
                l.inbox.append((self.id, bytes(msg)))

    def recv(self):
        if self.inbox:
            host, msg = self.inbox.pop(0)
            return bytearray(host), bytearray(msg)
        return None, None


def shot(a, name):
    c = PilCtx(3)
    a.draw(c)
    c.finish(os.path.join(OUT, name))
    print("wrote", name)


def settle(a, others, n=10):
    for _ in range(n):
        for o in others:
            o.lobby_step(DT)
        bs.tick(a)


air = Air()
mine = Link(air, bytes([2, 0, 0, 0, 9, 1]))
others = []
for i, (nm, dv) in enumerate(zip(NAMES, DEVS)):
    o = duel.Duel(Link(air, bytes([2, 0, 0, 0, 9, 2 + i])), nm, 2 + i)
    o.device = dv
    others.append(o)
a = ace_commander.AceCommander()
a.platform.radio = lambda: mine
bs.choose(a, "MULTIPLAYER")
bs.tick(a, fresh=["CONFIRM"])           # HOST A GAME
bs.tick(a, fresh=["JOYRIGHT"])          # FREE FOR ALL
bs.tick(a)
settle(a, others)
for o in others:
    o.join(o.hosts()[0])
    settle(a, others, 4)
settle(a, others)
shot(a, "lobby_host_ffa.png")
bs.tick(a, fresh=["JOYRIGHT"])          # TEAMS
bs.tick(a)
settle(a, others)
shot(a, "lobby_host_teams.png")
bs.tick(a, fresh=["JOYRIGHT"])          # CAPTURE FLAG: RINGS (build 261)
bs.tick(a)
settle(a, others)
shot(a, "lobby_host_ctf.png")
bs.tick(a, fresh=["JOYLEFT"])           # (back to TEAMS for the guest's page)
bs.tick(a)
settle(a, others)
# a guest's page: draw the app as the second player would see it
b = ace_commander.AceCommander()
b.duel = others[1]
b.mode = a.mode
shot(b, "lobby_joined.png")
# build 240: the PLAYER page (SHIP its type) and combat practice's page (SHIP)
p = ace_commander.AceCommander()
p.mp_ship = 2
p.mode = "player"
p.pl_sel = 1
shot(p, "player_page.png")
p.mode = "practice"
p.p_sel = 2
shot(p, "practice_page.png")
p._open_ships("practice")
p.ship_sel = 2
p.ship_spin = 0.9
shot(p, "ship_picker.png")
from ace_commander import config as config_
config_.wide = 1.78
config_.device_type = 4         # a Pi 5: the smaller facts (build 245)
p.ship_sel = 15                 # the Constrictor: a long line
shot(p, "ship_picker_wide.png")
config_.wide = 0
config_.device_type = 0
