"""The server (plans/SPECTATOR.md phase 2, build 184; Brian, 2026-12-01: "The spectator should
host the game, server setup on first screen ... lobby on the other. When game started
switches to spectator mode. Server has option to end match and return to lobby").

The Pi hosts a multiplayer game with no ship of its own, so four badges (or computers) can
play and none of them does the host's work: the pirates, the convoy, the station, the
scores (STATE), START. It is `duel.Duel` with `is_server` set: its HELLO says SERVER, its
guests are players 1-4 and it is slot 0 (as any host) with no ship. It flies a Game of its own for the
host's side (the pirates are ordinary ships in it), with its own ship parked out of the way,
invulnerable, never sent.

The spectator watches the same game. One link has one reader, so `Tee` hands every packet
heard to both, and what the server sends to the spectator too (with the server's id), so
the spectator hears the server's STATE and NPCS like anyone else's.

Computer pilots (build 254, bots.py) are more readers of the same link, each with its own
player id: what one sends goes out under its id (send_as) and to every other reader here.
"""
import importlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import envelope                     # noqa: E402
import spectate                     # noqa: E402
import bots                         # noqa: E402  (after spectate: build 254)

duel = spectate.duel
game = spectate.game
rules = importlib.import_module(spectate.PKG + ".rules")

SPECTATOR_ID = b"\x53\x50\x45\x43\x54\x52"   # "SPECTR": the spectator's side of the Tee
END_AGAIN = 2.0                     # E then E within this: end the game (server_view)


class _Side:
    """One reader's side of a Tee: its own queue, sending through the Tee."""

    def __init__(self, tee, ident, echo):
        self.tee = tee
        self.id = ident
        self.inbox = []
        self.echo = echo            # this side's sends are given to the other side too

    def send(self, msg):
        self.tee.send(self, msg)

    def recv(self):
        self.tee.pump()
        if self.inbox:
            return self.inbox.pop(0)
        return None, None

    def __getattr__(self, name):    # net_info, version_issues... from the real link
        return getattr(self.tee.link, name)


def send_as(link, ident, msg):
    """msg out on link as from player ident (a computer pilot's, build 254)."""
    f = getattr(link, "send_as", None)
    if f is not None:
        f(ident, msg)
    else:
        link.send_raw(envelope.wrap(ident, msg))


class Tee:
    """One link, several readers: the server, the spectator and the computer pilots (bots).
    Everything heard goes to all of them; what one sends goes to the others too, as from
    its id (the server's own to the spectator as from the server)."""

    def __init__(self, link):
        self.link = link
        self.server = _Side(self, link.id, True)
        self.spectator = _Side(self, SPECTATOR_ID, False)
        self.bots = []              # the computer pilots' sides
        self.own = {bytes(link.id)}     # ids sent from here: their echoes are dropped

    def add_bot(self, ident):
        """A side for a computer pilot with player id ident."""
        side = _Side(self, bytes(ident), True)
        self.bots.append(side)
        self.own.add(side.id)
        mine = getattr(self.link, "own", None)      # (net_relay: not passed on again)
        if mine is not None:
            mine.add(side.id)
        return side

    def drop_bot(self, side):
        if side in self.bots:
            self.bots.remove(side)
        self.own.discard(side.id)
        mine = getattr(self.link, "own", None)
        if mine is not None:
            mine.discard(side.id)

    def _readers(self, but=None):
        out = [self.server, self.spectator] + self.bots
        return [r for r in out if r is not but]

    def pump(self):
        while True:
            host, msg = self.link.recv()
            if msg is None:
                return
            host, msg = bytes(host), bytes(msg)
            if host in self.own:
                continue                # our own (or a pilot's), back from a broadcast
            for r in self._readers():
                r.inbox.append((host, msg))

    def send(self, side, msg):
        if side is self.spectator:
            return                      # the spectator never sends
        msg = bytes(msg)
        if side is self.server:
            self.link.send(msg)
        else:
            send_as(self.link, side.id, msg)
        for r in self._readers(side):
            r.inbox.append((side.id, msg))

    def close(self):
        close = getattr(self.link, "close", None)
        if close is not None:
            close()


class Server:
    """Hosts as a server: the lobby (setup and who has joined), then the game, until it
    ends (GAME OVER, everyone gone) or end_game(); then the lobby again, as set up."""

    def __init__(self, link, ships, name="SERVER"):
        self.tee = Tee(link)
        self.ships = ships
        d = self.duel = duel.Duel(self.tee.server, name, 1)
        d.is_server = True
        d.served = True
        self.spec = spectate.Spectator(self.tee.spectator)
        self.g = None
        self.notice = None          # why the last game ended (the setup screen shows it)
        self.results_sent = False   # this game's RESULTS have gone (build 221)
        self.on = True              # hosting (OFF: watching others' games only)
        d.cpu_n = 0                 # COMPUTER PILOTS (build 254, bots.py): how many
        d.cpu_skill = bots.NORMAL   # and how good
        self.bots = bots.Bots(self)
        d.host()

    @property
    def flying(self):
        return self.duel.flying

    def set_on(self, on):
        """Host (badges see SERVER in their lobby) or not (only watch)."""
        self.on = bool(on)
        if self.on:
            self.duel.host(self.duel.mode)
        else:
            self.duel.leave()

    def can_start(self):
        return self.duel.can_start()

    def start(self):
        """START: the guests fly, and so does our Game (the host's side)."""
        d = self.duel
        if not self.on:
            return False
        self.bots.fill()            # (the computer pilots' last place, kept open till now)
        if not d.start_game():
            return False
        self.g = g = game.Game(self.ships)
        g.rules = rules.GameRules(False)
        g.god = True                # nothing hurts the parked ship (duel.SERVER_PARK)
        d.start(g)
        g.speed = 0.0
        self.notice = None
        self.results_sent = False   # (each player's RESULTS at the game's end: build 221)
        return True

    def step(self, dt):
        """Each frame: the lobby, or the game (our Game flown, the duel's host work)."""
        d = self.duel
        if not d.flying:
            if self.on:
                d.lobby_step(dt)
            else:
                self.tee.pump()     # (the spectator reads its side)
                self.tee.server.inbox.clear()
            self.bots.step(dt)
            return
        self.bots.step(dt)          # (the pilots fly before the server hears them)
        g = self.g
        g.step(dt, 0.0, 0.0, -1.0, False, False)
        g.speed = 0.0               # parked
        d.flight_step(g, dt)
        lines = self.spec.game_results
        if lines is not None and d.final and d.result and not self.results_sent:  # each player's
            self.results_sent = True                        # own results, at the game's end
            d.send_results([(l.slot, l.kills, l.deaths, l.rating, l.points, l.mask())
                            for l in lines])
        if d.ended is not None:     # GAME OVER, or everyone left: back to the lobby
            self.notice = d.ended
            self._back()

    def end_game(self):
        """The server ends the game: END to everyone (their lobbies say so), then ours."""
        d = self.duel
        if not d.flying:
            return
        for _ in range(duel.END_TIMES):
            d._say(duel.FLYING, duel.END_PKT)
        d.ended = "GAME ENDED"
        self.notice = "GAME ENDED BY THE SERVER"
        self._back()

    def _back(self):
        d = self.duel
        mode = d.mode
        d.ended = None if d.ended == "GAME ENDED" else d.ended
        d.stop(self.g)
        self.g = None
        if self.on and d.role != duel.HOST:     # (a party's stop already hosts again, and
            d.host(mode)            # hosting again, as set up    # its waiting room: build 265)

    def close(self):
        self.bots.close()
        self.tee.close()
