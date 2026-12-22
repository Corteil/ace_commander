"""The multiplayer modes against computer pilots, on one PicoSystem with no radio: DUEL, FREE
FOR ALL, TEAMS and CAPTURE FLAG (Brian, 2026-12-22). Not duel.py, which keeps games on several
devices in step and is too big for this one: here every pilot is one of the game's own ships in
the one Game, flown by Game._think, whose ships can already hunt each other (Obj.prey).

Fight is the Game with pilots in it; Match keeps the score, brings back whoever is shot down,
picks each pilot's target, and moves the flags. Pilot 0 is you.
"""
import random

import game

PRACTICE, DUEL, FREE, TEAMS, FLAG = range(5)
NAMES = ("PRACTICE", "DUEL", "FREE FOR ALL", "TEAMS", "CAPTURE FLAG")
SIZES = (("WAVES", "WAVES"), ("1 AGAINST 1", "1 AGAINST 1"), ("3 PILOTS", "5 PILOTS"),
         ("2 A SIDE", "3 A SIDE"), ("2 A SIDE", "3 A SIDE"))
TARGET = (0, 3, 6, 10, 3)       # the score that ends a match: kills, or flags brought home
TIME = 180.0                    # or this many seconds
PILOTS = ("YOU", "BLADE", "FANG", "GHOST", "HAWK", "DART")
SHIPS = ("COBRA MK III", "MAMBA", "COBRA MK I", "VIPER", "KRAIT", "ASP MK II", "FER DE LANCE",
         "GECKO", "ADDER", "MORAY")
COLOURS = ((1, 1, 1), (1, 0.45, 0.3), (1, 0.85, 0.2), (1, 0.4, 1), (0.6, 0.8, 1), (1, 0.6, 0.1))
OURS = (0.3, 0.9, 1)            # the teams' colours: yours,
THEIRS = (1, 0.35, 0.3)         # and the other
BACK = 3.0                      # seconds until whoever was shot down is back
ENERGY = (90.0, 160.0)          # the least and most energy a pilot's ship has
RELOAD = (0.75, 0.6, 0.5)       # by level, the wait between a pilot's shots, of a practice ship's
PUNCH = (1.2, 1.2, 1.2)         # and how much harder they hit you than one
AIM = 8                         # a pilot aims as practice's ships do in this wave
MEND = 2.0                      # energy a second it gets back (as your shields do)
RING_Z = 3500.0                 # the rings are this far either side of the middle,
RING_R = 480.0                  # and this near one's middle is through it
FAR = 14000.0                   # game.DESPAWN: practice's ships are gone past this


class Fight(game.Game):
    match = None                # a Match, or None: combat practice, just as the game has it
    hits = 1.0                  # DEBUG > DAMAGE: every hit on you, times this
    now = None                  # whose turn it is in _think: who a hit is by

    def _think(self, o, dt):
        self.now = o
        m = self.match
        if m is None or o.kind != "ship" or (self.frame + o.slot) % game.THINK_EVERY \
                or not m.think(o, dt):
            cool = o.cool
            super()._think(o, dt)
            if m is not None and o.cool > cool:     # it has fired
                o.cool *= RELOAD[self.level]
        self.now = None

    def _launch(self, ship):
        super()._launch(ship)
        self.new[-1].net_slot = ship.net_slot

    def _hurt(self, damage):
        m = self.match
        was = self.over
        if m is not None and self.now is not None:
            damage *= PUNCH[self.level]
        super()._hurt(damage * self.hits)
        if m is not None:
            if self.now is not None:
                m.hit_by = self.now.net_slot
            if self.over and not was:
                m.down(0, m.hit_by)

    def _kill(self, o, mine=False, credit=True):
        m = self.match
        if m is None or o.kind != "ship":
            super()._kill(o, mine, credit)
            return
        if o.dead:
            return
        o.dead = True
        self._boom(o.x, o.y, o.z, 16)
        self.sfx("explode")
        # (your laser and ramming come after every ship's turn, your missile has slot 0)
        m.down(o.net_slot, 0 if self.now is None else self.now.net_slot)


class Match:
    def __init__(self, g, mode, size):
        """g: a Fight, reset and fitted out for you."""
        self.g = g
        self.mode = mode
        n = 1 if mode == DUEL else 3 + 2 * size
        self.teamed = mode >= TEAMS
        # yours first: 0 0 1 1, or 0 0 0 1 1 1; else everyone's own
        half = (n + 1) // 2
        self.team = [(i // half if self.teamed else i) for i in range(n + 1)]
        self.score = [0] * (2 if self.teamed else n + 1)
        self.kills = [0] * (n + 1)
        self.ship = [None] * (n + 1)
        self.type = [None]
        names = list(SHIPS)
        for i in range(n):
            self.type.append(names.pop(random.randrange(len(names))))
        self.back = [0.0] * (n + 1)     # seconds until each is flying again
        self.left = TIME
        self.done = False
        self.hit_by = 0
        self.why = ""
        self.rings = None
        self.carrier = [None, None]     # who has each team's flag (a pilot's number)
        game.DESPAWN = 1e9              # nobody is lost for flying off
        g.match = self
        g.quiet = True                  # no waves and no rocks
        g.wave = AIM
        if mode == FLAG:
            bp = g.types["RING"]
            self.rings = []
            for t in (0, 1):
                r = game.Obj(bp, "mark", 0.0, 0.0, (-RING_Z if t == 0 else RING_Z) + RING_Z - 1500)
                r.rgb = THEIRS if t else OURS
                self.rings.append(r)
                g.new.append(r)
        for i in range(1, n + 1):
            self.launch(i, True)
        g.say(NAMES[mode], 2.5)

    # ---- coming and going ------------------------------------------------------
    def launch(self, i, first=False):
        """Pilot i's ship, new: near its own ring, or somewhere round you."""
        g = self.g
        bp = g.types[self.type[i]]
        ours = self.teamed and self.team[i] == 0
        if self.rings is not None:
            r = self.rings[self.team[i]]
            x, y, z = r.x, r.y, r.z
            d = 1500
        elif ours and first:
            x = y = 0.0
            z = 1200.0
            d = 900
        else:
            x = y = z = 0.0
            d = 6000
        ax, ay, az = game._unit(game._rnd(-1, 1), game._rnd(-0.6, 0.6),
                                game._rnd(0.5 if first else -1, 1))
        o = game.Obj(bp, "ship", x + ax * d, y + ay * d, z + az * d)
        game._look(o.m, *game._unit(-o.x - 1.0, -o.y, -o.z))
        o.net_slot = i
        o.leveled = True
        o.energy = o.max_energy = max(ENERGY[0], min(ENERGY[1], o.energy))
        o.speed = bp.speed * 0.5
        o.has_pod = False
        o.friend = ours
        o.rgb = (OURS if ours else THEIRS) if self.teamed else COLOURS[i]
        self.ship[i] = o
        g.new.append(o)

    def down(self, i, by):
        """Pilot i has been shot down by pilot by (itself: nobody's doing)."""
        self.back[i] = BACK
        self.ship[i] = None
        good = by != i and self.team[by] != self.team[i]
        if good:
            self.kills[by] += 1
            if self.mode != FLAG:
                self.score[self.team[by]] += 1
        self.drop(i)
        g = self.g
        if i == 0:
            self.why = "SHOT DOWN BY " + PILOTS[by] if by else "SHIP LOST"
            g.missiles = g.max_missiles
        elif by == 0:
            g.say("YOU GOT " + PILOTS[i] if good else PILOTS[i] + " WAS A FRIEND")
        elif g.msg_t <= 0:
            g.say(PILOTS[by] + " GOT " + PILOTS[i], 1.5)

    def again(self):
        """You are back: all as new, near your ring or away from the fight."""
        g = self.g
        g.over = False
        g.shield = g.hull = 100.0
        g.heat = 0.0
        g.hot = False
        g.speed = 14.0
        g.msg_t = 0.0
        self.hit_by = 0
        if self.rings is not None:
            r = self.rings[0]
            x, y, z = r.x, r.y, r.z + 1500.0
        else:
            x, y, z = [game._rnd(-4000, 4000) for _ in range(3)]
        for o in g.objs:
            o.x -= x
            o.y -= y
            o.z -= z
            if o.kind == "missile":
                o.dead = True

    # ---- the pilots ---------------------------------------------------------------
    def enemy(self, i, j):
        return self.team[i] != self.team[j] and (
            not self.g.over if j == 0 else self.ship[j] is not None)

    def think(self, o, dt):
        """Pilot o's turn: its target, or if it is after a flag its flying too (then True)."""
        i = o.net_slot
        if o.energy < o.max_energy:
            o.energy = min(o.max_energy, o.energy + MEND * (o.think_t + dt))
        if o.state == "flee" and o.energy > o.max_energy * 0.45:
            o.state = "attack"
        goal = self.goal(i, o)
        if goal is not None:
            return self.fly(o, goal, dt)
        # who to go for: whoever has our flag, else the nearest, looked at again now and then
        t = self.carrier[self.team[i]] if self.teamed else None
        if t is None:
            if o.net_type > 0 and o.net_prey is not None and self.enemy(i, o.net_prey):
                o.net_type -= 1
                t = o.net_prey
            else:
                o.net_type = 20
                best = None
                for j in range(len(self.team)):
                    if self.enemy(i, j):
                        p = self.ship[j]
                        x, y, z = (o.x, o.y, o.z) if p is None else (p.x - o.x, p.y - o.y, p.z - o.z)
                        d = x * x + y * y + z * z
                        if best is None or d < best:
                            best = d
                            t = j
        elif not self.enemy(i, t):
            t = None
        o.net_prey = t
        if t is None:           # nobody left to fight just now
            o.prey = None
            o.state = "patrol"
        else:
            o.prey = self.ship[t]       # (None for you, as Game._think has it)
            if o.state == "patrol":
                o.state = "attack"
        return False

    def goal(self, i, o):
        """The ring pilot i is making for: home with their flag, or theirs to take it."""
        if self.rings is None:
            return None
        t = self.team[i]
        if self.carrier[1 - t] == i:
            return self.rings[t]
        # one pilot a side goes for the flag (yours only while you haven't got it)
        if self.carrier[1 - t] is None and i == (len(self.team) - 1 if t else 1):
            return self.rings[1 - t]
        return None

    def fly(self, o, r, dt):
        """Straight for ring r, flat out."""
        dt += o.think_t
        o.think_t = 0.0
        if o.hit > 0:
            o.hit -= dt
        o.beam = o.shot = 0.0
        o.prey = None
        o.net_prey = None
        o.state = "patrol"
        x, y, z = game._unit(r.x - o.x, r.y - o.y, r.z - o.z)
        game._turn(o.m, x, y, z, game.TURN_RATE * dt)
        o.speed += (o.bp.speed - o.speed) * min(1.0, 2.0 * dt)
        game._move(o, o.speed * game.SPEED_K * dt / game.THINK_EVERY)
        return True

    # ---- the flags ------------------------------------------------------------------
    def drop(self, i):
        """Pilot i's flag, if it had one, goes home."""
        for t in (0, 1):
            if self.carrier[t] == i:
                self.carrier[t] = None
                self.g.say("YOUR FLAG IS HOME" if t == 0 else "THEIR FLAG IS HOME", 2.0)

    def flags(self):
        g = self.g
        for i in range(len(self.team)):
            p = self.ship[i]
            if p is None and (i or g.over):
                continue
            t = self.team[i]
            for k in (0, 1):
                r = self.rings[k]
                x, y, z = r.x, r.y, r.z
                if p is not None:
                    x -= p.x
                    y -= p.y
                    z -= p.z
                if x * x + y * y + z * z > RING_R * RING_R:
                    continue
                if k != t and self.carrier[k] is None:
                    self.carrier[k] = i
                    g.say("YOU HAVE THE FLAG" if i == 0 else PILOTS[i] + " HAS "
                          + ("THEIR FLAG" if t == 0 else "YOUR FLAG"), 2.5)
                    g.sfx("lock" if t == 0 else "incoming")
                elif k == t and self.carrier[1 - t] == i and self.carrier[t] is None:
                    # (home, but only while your own flag is there too)
                    self.carrier[1 - t] = None
                    self.score[t] += 1
                    g.say("FLAG WON" if t == 0 else "FLAG LOST", 2.5)
                    g.sfx("upgrade" if t == 0 else "crash")

    # ---- a frame -----------------------------------------------------------------------
    def step(self, dt):
        """After Game.step."""
        if self.done:
            return
        g = self.g
        self.left -= dt
        for i in range(len(self.back)):
            if self.back[i] > 0:
                self.back[i] -= dt
                if self.back[i] <= 0:
                    if i:
                        self.launch(i)
                    else:
                        self.again()
        if self.rings is not None:
            self.flags()
        if self.left <= 0 or max(self.score) >= TARGET[self.mode]:
            self.left = max(0.0, self.left)
            self.done = True
            g.lock = None
            g.sfx("upgrade" if self.result() == "YOU WIN" else "die")

    def best(self):
        """The best score but yours."""
        return max(self.score[1:])

    def result(self):
        a, b = self.score[0], self.best()
        return "YOU WIN" if a > b else "YOU LOSE" if a < b else "A DRAW"

    def table(self):
        """The pilots, most kills first: [(name, kills, team)]."""
        out = [(self.kills[i], -i) for i in range(len(self.kills))]
        out.sort(reverse=True)
        return [(PILOTS[-i], k, self.team[-i]) for k, i in out]

    def end(self):
        """The Game back to how combat practice wants it."""
        game.DESPAWN = FAR
        self.g.match = None
        self.g.quiet = False
