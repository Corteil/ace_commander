"""The server (server.py, build 184; plans/SPECTATOR.md phase 2): the Pi hosts with no
ship, four badges join it as slots 0-3, the countdown, its pirates go for the players, it
scores, its spectator sees everything, GAME OVER and "end game" take everyone back to the
lobby. Real Duels and Games (the badges' code) on a pretend radio.

    python3 hosts/pi/tests/test_pi_server.py
"""
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from spectate_rig import Air, Link, DT, NAMES, SHIPS, duel, game, rules   # noqa: E402

import server               # noqa: E402

fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (("  " + str(extra)) if extra and not cond else ""))
    if not cond:
        fails.append(name)


class Table:
    """A server and n badges on one radio."""

    def __init__(self, mode, n, seed=1, setup=None):
        self.air = Air()
        self.slink = Link(self.air, bytes([7, 7, 7, 7, 7, seed]))
        self.srv = server.Server(self.slink, SHIPS)
        self.srv.duel.set_mode(mode)
        if setup is not None:
            setup(self.srv.duel)
        self.d = [duel.Duel(Link(self.air, bytes([2, 0, 0, 0, seed, i + 1])), NAMES[i], i + 1)
                  for i in range(n)]
        self.g = [None] * n
        self.seed = seed
        self.lobby()

    def lobby(self, n=8):
        for _ in range(n):
            self.srv.step(DT)
            self.srv.spec.step(DT)
            for i, d_ in enumerate(self.d):
                if not d_.flying:
                    d_.lobby_step(DT)
                    if d_.go:               # START heard: fly
                        random.seed(self.seed * 10 + i)
                        g = game.Game(SHIPS)
                        g.rules = rules.GameRules(False)
                        self.g[i] = g
                        d_.start(g)

    def join_all(self):
        for d_ in self.d:
            hs = d_.hosts()
            if hs:
                d_.join(hs[0])
            self.lobby()

    def fly(self, n):
        for _ in range(n):
            self.srv.step(DT)
            self.srv.spec.step(DT)
            for i, d_ in enumerate(self.d):
                if d_.flying:
                    g = self.g[i]
                    g.step(DT, 0.0, 0.0, -1.0, False, False)
                    d_.flight_step(g, DT)
                else:
                    d_.lobby_step(DT)
                    if d_.go:
                        random.seed(self.seed * 10 + i)
                        g = game.Game(SHIPS)
                        g.rules = rules.GameRules(False)
                        self.g[i] = g
                        d_.start(g)


# ---- the lobby: badges see a SERVER with four places --------------------------------------
duel.COUNTDOWN = 0.0
T = Table(duel.FFA, 4)
hs = T.d[0].hosts()
check("lobby: the badges see the server's game", len(hs) == 1 and hs[0].role == duel.SERVER
      and hs[0].name == "SERVER", [(p.name, p.role) for p in hs])
check("lobby: a server has MAX_PLAYERS places (it takes none)", hs and hs[0].open_slots() == duel.MAX_PLAYERS,
      hs and hs[0].open_slots())
T.join_all()
check("lobby: all four joined", len(T.srv.duel.guests) == 4 and all(d_.accepted() for d_ in T.d))
check("lobby: the badges' party lists four players 1-4, no server",
      [s for _, _, s, _ in T.d[2].party()] == [1, 2, 3, 4], T.d[2].party())
check("lobby: the server can start", T.srv.can_start()[0], T.srv.can_start())

# ---- START: slots 0-3, the server SERVER_SLOT with no ship --------------------------------
check("start", T.srv.start())
T.lobby(3)
check("start: every badge flying, players 1-4 in join order (the server 0)",
      all(d_.flying for d_ in T.d) and [d_.slot for d_ in T.d] == [1, 2, 3, 4], [d_.slot for d_ in T.d])
check("start: the badges know it's a server's game", all(d_.served for d_ in T.d))
check("start: each badge's roster: the other three players, not the server",
      all(sorted(d_.roster) == sorted({1, 2, 3, 4} - {d_.slot}) for d_ in T.d))
check("start: nobody hosts on a badge", not any(d_.hosting() for d_ in T.d))
check("start: the server does, as slot 0", T.srv.duel.hosting() and T.srv.duel.slot == 0)
sent0 = T.slink.sent
T.fly(10)
poses = sum(1 for l in T.air.links if l is not T.slink
            for h, m in l.inbox if h == T.slink.id and m[2] == 1)     # netplay.POSE
check("flying: the server sends no pose (it has no ship)", poses == 0)
check("flying: the server's ship parked far above", T.srv.g.world_pose()[1] > 50000)
check("flying: the badges see each other (three ships each)",
      all(len([o for o in g.objs if o.kind == "player"]) == 3 for g in T.g))
S = T.srv.spec
check("spectator: four players in its roster, 1-4, shown as 1-4", sorted(S.roster) == [1, 2, 3, 4]
      and S.served and [S.number(p) for p in S.players_in()] == [1, 2, 3, 4], sorted(S.roster))
import math as _m           # noqa: E402
starts = [T.g[i].world_pose()[:3] for i in range(4)]
check("start: four different starting places", min(_m.dist(a, b) for i, a in enumerate(starts)
                                                     for b in starts[i + 1:]) > 1000, starts)

# ---- scoring: the server scores a kill; everyone and the spectator hear it -----------------
T.d[1].last_by, T.d[1].last_by_t = 1, 0.0  # BEN (player 2) destroyed by ANN (player 1)
T.g[1]._hurt(1000.0)
T.fly(6)
check("score: the server counts ANN's kill", T.srv.duel.scores[1] == 1, T.srv.duel.scores)
check("score: every badge has it (the server's STATE)", all(d_.scores[1] == 1 for d_ in T.d),
      [d_.scores for d_ in T.d])
check("score: the spectator too", S.scores[1] == 1, S.scores)

# ---- end game: the server ends it; everyone back in the lobby, told why ---------------------
T.srv.end_game()
T.fly(4)
check("end: the server back to hosting, saying so", not T.srv.flying and T.srv.duel.role == duel.HOST
      and T.srv.notice == "GAME ENDED BY THE SERVER")
ended = [d_.notice for d_ in T.d]
check("end: every badge's game ended", all(d_.ended == "SERVER ENDED THE GAME" for d_ in T.d),
      [d_.ended for d_ in T.d])
for d_, g_ in zip(T.d, T.g):
    if d_.ended:
        d_.stop(g_)
check("end: they were told the server ended it",
      all(d_.notice == "SERVER ENDED THE GAME" for d_ in T.d), [d_.notice for d_ in T.d])

# ---- pirates: the server's go for the players, not its parked ship ------------------------
T = Table(duel.COOP, 2, seed=3)
T.join_all()
T.srv.start()
T.lobby(3)
T.fly(int((duel.WAVE_FIRST + duel.FLANK_DELAY + 2) / DT))
pir = [o for o in T.srv.g.objs if o.kind == "ship"]
check("pirates: the server's wave: one a player (no ship of its own: build 223)", len(pir) == 2, len(pir))
check("pirates: each after the convoy or a player (never the server, slot 0)",
      pir and all(o.net_prey in ("c", 1, 2) for o in pir), [o.net_prey for o in pir])
check("pirates: the badges see them", all(len([o for o in g.objs if o.kind == "npc"]) >= 2 for g in T.g))

# ---- GAME OVER: ROUNDS 1, LIVES 1: the last one left wins, everyone back to the lobby -------
def one(h):
    h.rounds = 1
    h.lives = 1


T = Table(duel.FFA, 2, seed=5, setup=one)
T.join_all()
T.srv.start()
T.lobby(3)
T.fly(3)
T.d[1].last_by, T.d[1].last_by_t = 1, 0.0
T.g[1]._hurt(1000.0)
T.fly(6)
check("game over: ANN (player 1) wins it", T.srv.duel.result == 11 and all(d_.final for d_ in T.d),
      T.srv.duel.result)
T.fly(int(duel.FINAL_FOR / DT) + 10)
check("game over: the server back in its lobby with the result", not T.srv.flying
      and T.srv.notice == "ANN WON", T.srv.notice)
check("game over: the badges' games ended with the result",
      [d_.ended for d_ in T.d] == ["YOU WON", "ANN WON"], [d_.ended for d_ in T.d])
gr = T.srv.spec.game_results
check("results (build 208): the game's kept after it ends, the winner first",
      gr is not None and gr[0].name == "ANN" and gr[0].kills == 1 and gr[1].deaths == 1,
      gr and [(l.name, l.kills, l.deaths) for l in gr])
check("results: numbers as the server shows them, colours kept", [l.number for l in gr] == [1, 2]
      and all(len(l.rgb) == 3 for l in gr), [(l.number, l.rgb) for l in gr])
check("results: everyone has an award", all(l.awards for l in gr), [l.award_names() for l in gr])
by_slot = dict((l.slot, l) for l in gr)
check("RESULTS (build 221): each badge has its own line from the server",
      all(d_.results == (by_slot[d_.slot].kills, by_slot[d_.slot].deaths, by_slot[d_.slot].rating,
                         by_slot[d_.slot].points, by_slot[d_.slot].mask()) for d_ in T.d),
      [(d_.slot, d_.results) for d_ in T.d])
check("RESULTS: sent only once a game", T.srv.results_sent and T.srv.duel.results_t <= 0)

# ---- the countdown (COUNTDOWN 3 s): held at the start, numbers on screen, then GO -----------
duel.COUNTDOWN = 3.0
T = Table(duel.FFA, 2, seed=6)
T.join_all()
T.srv.start()
T.lobby(3)
g = T.g[0]
p0 = g.world_pose()[:3]
T.fly(int(1.0 / DT))
check("countdown: the badges held at their starts, counting", T.d[0].frozen() and g.msg in ("3", "2")
      and abs(g.world_pose()[2] - p0[2]) < 1, (g.msg, g.world_pose()[:3], p0))
check("countdown: the match clock waits", T.srv.duel.mtime == 0.0 and T.d[0].mtime == 0.0)
T.fly(int(2.5 / DT))
check("countdown: GO, then they fly", not T.d[0].frozen() and g.msg == "GO!" and g.speed > 0,
      (g.msg, g.speed))

# ---- the window (server_view): setup and lobby, START, the views, E twice, the lobby again ----
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame               # noqa: E402
import server_view          # noqa: E402

pygame.init()
W, H = 960, 540
surf = pygame.Surface((W, H))
SHOTS = sys.argv[1] if len(sys.argv) > 1 else None


def lit(x0, y0, x1, y1):
    n = 0
    for x in range(int(x0), int(x1), 2):
        for y in range(int(y0), int(y1), 2):
            c = surf.get_at((x, y))
            if c.r or c.g or c.b:
                n += 1
    return n


def shot(name):
    if SHOTS:
        os.makedirs(SHOTS, exist_ok=True)
        pygame.image.save(surf, os.path.join(SHOTS, name + ".png"))


duel.COUNTDOWN = 3.0
t = [0.0]
air = Air()
slink = Link(air, b"\x07" * 6)
app = server_view.ServerApp(slink, SHIPS, surf, clock=lambda: t[0])
badges = [duel.Duel(Link(air, bytes([2, 0, 0, 0, 9, i + 1])), NAMES[i], i + 1) for i in range(2)]
bg = [None, None]


def tick(n=1):
    for _ in range(n):
        t[0] += DT
        app.step(DT)
        for i, d_ in enumerate(badges):
            if d_.flying:
                bg[i].step(DT, 0.0, 0.0, -1.0, False, False)
                d_.flight_step(bg[i], DT)
            else:
                d_.lobby_step(DT)
                if d_.go:
                    bg[i] = game.Game(SHIPS)
                    bg[i].rules = rules.GameRules(False)
                    d_.start(bg[i])
    app.draw()


tick(8)
check("window: the setup and lobby first, hosting on", not app.watching() and app.srv.on
      and lit(0, 0, W // 2, H) > 100 and lit(W // 2, 0, W, H) > 50)
rows = server_view.setup_rows(app.srv.duel)
check("setup: HOSTING, COMPUTER PILOTS (build 254), MODE, TIME, LIVES, ROUNDS, PARTY lines "
      "(no team of its own)",
      rows[:3] == ["hosting", "cpu", "mode"] and {"time", "lives", "rounds", "party"} <= set(rows)
      and "team" not in rows, rows)
app.sel = 2
app.key(pygame.K_RIGHT)
check("setup: right on MODE: FREE FOR ALL", app.srv.duel.mode == duel.FFA)
for d_ in badges:
    d_.join(d_.hosts()[0])
    tick(8)
check("lobby: two badges joined", len(app.srv.duel.guests) == 2)
app.srv.duel.set_mode(duel.TEAMS)
tick(4)
shot("server_sides")
check("teams: a server's red and blue player can start (slot 0 isn't a player)",
      app.srv.can_start()[0] and [t for _, _, _, t in app.srv.duel.party()] == [0, 1],
      (app.srv.can_start(), app.srv.duel.party()))
app.srv.duel.set_mode(duel.FFA)
tick(4)
shot("server_setup")
app.key(pygame.K_RETURN)
tick(3)
check("start: Enter starts; the views; the badges fly", app.watching() and app.srv.flying
      and all(d_.flying for d_ in badges))
check("start: the countdown over the views", app.srv.duel.count_t > 0)
shot("server_countdown")
tick(int(3.5 / DT))
check("start: then the game runs", app.srv.duel.count_t == 0 and not badges[0].frozen())
app.key(pygame.K_e)
tick(1)
check("end: one E asks again (the game goes on)", app.srv.flying)
shot("server_end_prompt")
app.key(pygame.K_e)
tick(4)
check("end: E twice: the lobby again, saying so", not app.watching() and not app.srv.flying
      and app.srv.notice == "GAME ENDED BY THE SERVER")
check("end: the badges' games ended by the server",
      all(d_.ended == "SERVER ENDED THE GAME" for d_ in badges), [d_.ended for d_ in badges])
for d_, g_ in zip(badges, bg):
    d_.stop(g_)
tick(10)
check("end: the badges are back in the server's lobby list", all(d_.hosts() for d_ in badges))
app.srv.spec.game_results = gr      # (the finished game above)
app.srv.spec.results_t = 5.0
check("results: not before FINAL_DELAY after the last round", not app.final_up())
app.srv.spec.results_t = 10.5
app.draw()
shot("server_final_results")
check("results: the final results in the lobby first", app.final_up() and lit(0, 0, W, H) > 100, (app.final_up(), lit(0, 0, W, H), app.watching()))
app.key(pygame.K_SPACE)
check("results: any key puts them away (the lobby again)", not app.final_up())
app.key(pygame.K_ESCAPE)
check("keys: Esc once stays", app.key(pygame.K_UP))
check("keys: Esc twice leaves", app.key(pygame.K_ESCAPE) and not app.key(pygame.K_ESCAPE))

print()
if fails:
    print("%d FAILED: %s" % (len(fails), ", ".join(fails)))
    sys.exit(1)
print("ALL PI SERVER TESTS PASSED")
