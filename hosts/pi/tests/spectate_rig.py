"""A pretend radio, real Duels and Games, and a spectator on it (the spectator's tests)."""
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PI = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(PI))
sys.path.insert(0, PI)
sys.path.insert(0, os.path.join(REPO, "tests"))
sys.path.insert(0, os.path.dirname(REPO))
import badge_stubs as bs    # noqa: E402

bs.install()
import importlib            # noqa: E402

PKG = os.path.basename(REPO)
pkg = importlib.import_module(PKG)
duel = importlib.import_module(PKG + ".duel")
duel.COUNTDOWN = 0.0                # (no 3, 2, 1 for the spectator tests: build 184)
game = importlib.import_module(PKG + ".game")
rules = importlib.import_module(PKG + ".rules")
import spectate             # noqa: E402

SHIPS = pkg.ace.SHIPS
DT = 0.04


class Air:
    def __init__(self):
        self.links = []


class Link:
    def __init__(self, air, ident):
        self.air, self.id, self.inbox, self.sent = air, ident, [], 0
        air.links.append(self)

    def send(self, msg):
        self.sent += 1
        for l in self.air.links:
            if l is not self:
                l.inbox.append((self.id, bytes(msg)))

    def send_as(self, ident, msg):
        """As from another player (the server's computer pilots, build 254)."""
        self.sent += 1
        for l in self.air.links:
            if l is not self:
                l.inbox.append((bytes(ident), bytes(msg)))

    def recv(self):
        if self.inbox:
            host, msg = self.inbox.pop(0)
            return bytearray(host), bytearray(msg)
        return None, None


NAMES = ("ANN", "BEN", "CAT", "DAN")


class Match:
    """n players (the first hosts mode) and a spectator, all on one radio."""

    def __init__(self, mode, n, seed=1, device=None):
        self.air = Air()
        self.slink = Link(self.air, bytes([9, 9, 9, 9, 9, seed]))
        self.s = spectate.Spectator(self.slink)
        self.d = [duel.Duel(Link(self.air, bytes([2, 0, 0, 0, seed, i + 1])), NAMES[i], i + 1)
                  for i in range(n)]
        if device is not None:      # the players' device (build 235: rocks only on Pis)
            for d_ in self.d:
                d_.device = device
        h = self.d[0]
        h.host(mode)
        self.lobby()
        for j in self.d[1:]:
            j.join(j.hosts()[0])
            self.lobby()
        self.lobby()
        assert h.start_game(), h.can_start()
        self.g = []
        for i in range(n):
            random.seed(seed * 10 + i)
            g = game.Game(SHIPS)
            g.rules = rules.GameRules(False)
            self.g.append(g)
        h.start(self.g[0])
        self.lobby(2)
        for d_, g_ in zip(self.d[1:], self.g[1:]):
            d_.start(g_)
        for g_ in self.g:
            g_.speed = 0.0

    def lobby(self, n=8):
        for _ in range(n):
            for d_ in self.d:
                if not d_.flying:
                    d_.lobby_step(DT)
            self.s.step(DT)

    def fly(self, n, extra=()):
        for _ in range(n):
            for d_, g_ in zip(self.d, self.g):
                if d_.flying:
                    g_.step(DT, 0.0, 0.0, -1.0, False, False)
                    d_.flight_step(g_, DT)
            self.s.step(DT)
            for e in extra:
                e.step(DT)


