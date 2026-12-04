"""The server's results (build 208, plans/MULTIPLAYER_EXTRAS.md, Brian 2026-12-04: "kill
table, kills to death ratio, elite ratings for the match, badges ... sitting duck, cannon
fodder, missile magnet ... at the end of the game the above information should be
displayed"). Pi and PC only: the spectator (spectate.py) hears every packet and tells a
Tally what happened; the server shows the results when a round and the game end.

A Tally is one round (match); add() sums rounds into the game's. results() gives one line
per player: kills, deaths, K/D, the match score, the Elite rating and the awards.
Nothing here sends anything: results are for server-hosted games (Brian).
"""
import importlib
import os
import random

_REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_PKG = os.path.basename(_REPO)
duel = importlib.import_module(_PKG + ".duel")
commander = importlib.import_module(_PKG + ".commander")

# the match score (plans/MULTIPLAYER_EXTRAS.md; tuned after playing)
PTS_KILL = 10               # a player destroyed
PTS_PIRATE = 4              # a pirate destroyed
PTS_TAKE = 5                # a flag taken
PTS_CAPTURE = 15            # a flag brought home
PTS_DEFENDED = 15           # each defender, the convoy or station still there at the end
PTS_KILLED = -3             # destroyed by a player or the pirates
PTS_CRASH = -5              # crashed, the sun (destroyed by nobody)
PTS_TEAM_KILL = -10         # a team-mate destroyed

# the Elite rating from points a minute: at least RATE[i] gives the game's RANKS[i]
# (HARMLESS ... DEADLY, ACE, ELITE: commander.RANKS, ACE the game's own)
RATE = (-999.0, 2.0, 4.0, 6.0, 8.0, 11.0, 14.0, 17.0, 20.0, 24.0)
RANK_NAMES = tuple(r[0] for r in commander.RANKS)[:len(RATE)]
MIN_MINUTES = 1.0           # a short round is rated as if it were this long

SLOW = 6                    # a pose speed at or under this when destroyed: a sitting duck
GUARD_R = 3000.0            # a pirate destroyed this near the convoy or station: guarding it
NPC_CREDIT = 3.0            # a pirate's killer: whoever hit it last, this long before
SHOT_ON = 0.07              # seconds a pulse laser shot shows as FIRING (game.py: beam = 0.07;
                            # every multiplayer ship has the pulse laser): firing / SHOT_ON is
                            # the shots, near enough (poses come SEND_HZ 15 a second). Since
                            # build 220 the poses count each shot, and the time isn't used
SHARP_SHOTS = 20            # shots to count for SHARPSHOOTER
SPRAY_SHOTS = 20            # and for SPRAY AND PRAY (the most missed shots; build 213) and
                            # CAN'T HIT A BARN DOOR (the worst accuracy; build 214)
FINAL_DELAY = 10.0          # seconds after the last round ends before the full results
MAX_AWARDS = 2              # awards a player can have (Brian, 2026-12-04: "max 2 per player")
GHOST_MIN = 30.0            # seconds alive for GHOST
SLOTH_MIN = 30.0            # and for SLOTH (the lowest average speed alive)
SPEED_K = 1.0               # world units a second for each unit of pose speed (spectate sets
                            # game.SPEED_K): MARATHON RUNNER's distance

# the awards, in this order (Build B sends them as a mask: keep the order, add at the end)
GRIM_REAPER, SITTING_DUCK, CANNON_FODDER, MISSILE_MAGNET, ECM_WIZARD, SHARPSHOOTER, SPRAY, \
    SURVIVOR, KAMIKAZE, PIRATE_HUNTER, FLAG_RUNNER, GUARDIAN, TRAITOR, GHOST, \
    MOSTLY_HARMLESS, SLOTH, MARATHON, BARN_DOOR = range(18)
AWARD_NAMES = ("GRIM REAPER", "SITTING DUCK", "CANNON FODDER", "MISSILE MAGNET", "ECM WIZARD",
               "SHARPSHOOTER", "SPRAY AND PRAY", "SURVIVOR", "KAMIKAZE", "PIRATE HUNTER",
               "FLAG RUNNER", "GUARDIAN", "TRAITOR", "GHOST", "MOSTLY HARMLESS", "SLOTH",
               "MARATHON RUNNER", "CAN'T HIT A BARN DOOR")
AWARD_WHY = ("the most kills", "destroyed sitting still", "the most deaths",
             "the most missiles taken", "the most missiles beaten by ECM",
             "the best laser accuracy", "the most shots missed",
             "the longest life", "the most crashes", "the most pirates destroyed",
             "the most flags captured", "the most pirates stopped near the convoy",
             "destroyed a team-mate", "no hits taken", "the fewest kills",
             "the slowest flying", "the furthest flown", "the worst laser accuracy")


class Stat:
    """One player's counts for a round (or, summed, the game)."""

    FIELDS = ("kills", "deaths", "crashes", "pirate_deaths", "slow_deaths", "team_kills",
              "hits", "taken", "firing", "fired", "missile_hits", "missiles_taken", "ecm",
              "pirates", "guard", "takes", "captures", "alive", "longest", "points",
              "defended", "minutes", "flown", "lasers", "counted")

    def __init__(self, slot, name, team=0):
        self.slot = slot
        self.name = name
        self.team = team
        for f in self.FIELDS:
            setattr(self, f, 0)
        self.life = 0.0             # this life so far (seconds)
        self.victims = {}           # slot -> times destroyed by us
        self.killed_by = {}         # slot -> times that player destroyed us (build 217)
        self.last_by = None         # who did it last (a nemesis tie)

    def mean_speed(self):
        """Average speed while alive (world units a second)."""
        return self.flown / self.alive if self.alive > 0 else 0.0

    def shots(self):
        """Laser shots fired: counted by the poses (build 220), or else worked out from the
        time the pose showed FIRING (SHOT_ON)."""
        return self.lasers if self.counted else self.firing / SHOT_ON

    def misses(self):
        """Shots that hit nothing: the time spent firing and the accuracy together (build 213,
        Brian: SPRAY AND PRAY "should have a time element as well")."""
        return max(0.0, self.shots() - self.hits)

    def accuracy(self):
        """Laser hits (on players and pirates) for each shot, 0 to 1 (build 211, Brian)."""
        n = self.shots()
        return min(1.0, self.hits / n) if n > 0 else 0.0

    def kd(self):
        """K/D as shown: kills / deaths to one place, or the kills and a star (no deaths)."""
        if self.deaths == 0:
            return "%d*" % self.kills if self.kills else "-"
        return "%.1f" % (self.kills / float(self.deaths))

    def score(self):
        return (self.kills * PTS_KILL + self.pirates * PTS_PIRATE + self.takes * PTS_TAKE
                + self.captures * PTS_CAPTURE + self.defended * PTS_DEFENDED
                + (self.deaths - self.crashes) * PTS_KILLED + self.crashes * PTS_CRASH
                + self.team_kills * PTS_TEAM_KILL)

    def rating(self):
        """The Elite rating, 0 (HARMLESS) to 9 (ELITE), from points a minute."""
        ppm = self.score() / max(MIN_MINUTES, self.minutes)
        r = 0
        for i, t in enumerate(RATE):
            if ppm >= t:
                r = i
        return r


class Line:
    """One player's results, as shown."""

    def __init__(self, st, awards, order, nemesis=None):
        self.slot = st.slot
        self.nemesis = nemesis      # (name, times) of who destroyed them most, or None
        self.name = st.name
        self.team = st.team
        self.kills = st.kills
        self.deaths = st.deaths
        self.kd = st.kd()
        self.points = st.score()
        self.rating = st.rating()
        self.rank = RANK_NAMES[self.rating]
        self.awards = awards        # award numbers, the strongest first
        self.victims = [st.victims.get(s, 0) for s in order]    # the kill table's row
        self.crashes = st.crashes

    def award_names(self):
        return [AWARD_NAMES[a] for a in self.awards]

    def mask(self):
        m = 0
        for a in self.awards:
            m |= 1 << a
        return m


class Tally:
    """What happened in a round, player by player (slots as the game numbers them)."""

    def __init__(self, mode=duel.FFA):
        self.mode = mode
        self.stats = {}             # slot -> Stat
        self.last_hit = {}          # npc id -> (slot, seconds ago): who hit it last
        self.seconds = 0.0

    def player(self, slot, name, team=0):
        st = self.stats.get(slot)
        if st is None:
            st = self.stats[slot] = Stat(slot, name, team)
        st.name, st.team = name, team
        return st

    def _teamed(self):
        return duel.TEAMED[self.mode]

    # ---- what happened (spectate.py calls these) --------------------------------------

    def kill(self, victim, by, speed=99):
        """victim (a slot) destroyed by `by` (a slot, duel.NPC_SRC or duel.NOBODY)."""
        v = self.stats.get(victim)
        if v is None:
            return
        v.deaths += 1
        if v.life > v.longest:
            v.longest = v.life
        v.life = 0.0
        if speed <= SLOW:
            v.slow_deaths += 1
        if by in self.stats and by != victim:   # a player (a team-mate too; not the pirates)
            v.killed_by[by] = v.killed_by.get(by, 0) + 1    # (the nemesis)
            v.last_by = by
        if by == duel.NPC_SRC:
            v.pirate_deaths += 1
            return
        k = self.stats.get(by)
        if k is None or by == victim:
            v.crashes += 1          # a crash, the sun, the station: nobody's kill
            return
        if self._teamed() and k.team == v.team:
            k.team_kills += 1       # (not a kill: TRAITOR, and points off)
            return
        k.kills += 1
        k.victims[victim] = k.victims.get(victim, 0) + 1

    def hit(self, target, by):
        """A laser hit on a player (target) by `by` (a slot, or duel.NPC_SRC)."""
        t = self.stats.get(target)
        if t is not None:
            t.taken += 1
        k = self.stats.get(by)
        if k is not None and by != target:
            k.hits += 1

    def npc_hit(self, by, npc):
        """A laser hit by `by` on the host's ship npc (0: the convoy)."""
        k = self.stats.get(by)
        if k is not None:
            k.hits += 1
            if npc:
                self.last_hit[npc] = (by, 0.0)

    def npc_down(self, npc, near_guarded=False):
        """The host's ship npc destroyed: whoever hit it last (lately) gets it."""
        who = self.last_hit.pop(npc, None)
        if who is None or who[1] > NPC_CREDIT:
            return
        k = self.stats.get(who[0])
        if k is not None:
            k.pirates += 1
            if near_guarded:
                k.guard += 1

    def missile(self, shooter, target):
        """A missile launched; target ("p", slot) or ("n", npc id)."""
        k = self.stats.get(shooter)
        if k is not None:
            k.fired += 1
        if target[0] == "p":
            t = self.stats.get(target[1])
            if t is not None:
                t.missiles_taken += 1

    def gone(self, shooter, target, why, near):
        """A missile gone: why duel.GONE_HIT or GONE_ECM; near: at its target."""
        if why == duel.GONE_ECM:
            if target[0] == "p":
                t = self.stats.get(target[1])
                if t is not None:
                    t.ecm += 1
            return
        if near:
            k = self.stats.get(shooter)
            if k is not None:
                k.missile_hits += 1
            if target[0] == "n" and target[1]:
                self.last_hit[target[1]] = (shooter, 0.0)

    def flags(self, old, new, team_old, team_new):
        """Capture Flag: the carriers (one per flag) and team scores before and after."""
        for k in (0, 1):
            was, now = old[k], new[k]
            if was == now:
                continue
            if now != duel.NOBODY:
                st = self.stats.get(now)
                if st is not None:
                    st.takes += 1
            elif was != duel.NOBODY:
                st = self.stats.get(was)
                if st is not None and team_new[st.team] > team_old[st.team]:
                    st.captures += 1

    def shots(self, slot, n):
        """A pose from slot: n laser shots since its last one (build 220: the pose's count)."""
        st = self.stats.get(slot)
        if st is not None:
            st.lasers += n
            st.counted += 1

    def tick(self, dt, alive, firing, speeds=None):
        """Each frame: alive / firing, sets of slots; speeds, slot -> pose speed."""
        self.seconds += dt
        for s, st in self.stats.items():
            if s in alive:
                st.alive += dt
                st.life += dt
                if speeds:
                    st.flown += speeds.get(s, 0) * SPEED_K * dt
            if s in firing:
                st.firing += dt
        for n, (who, t) in list(self.last_hit.items()):
            self.last_hit[n] = (who, t + dt)

    def end(self, defenders_won=None):
        """The round is over. defenders_won: a convoy or station mode's result (True: it
        survived), given to each defender (team 0)."""
        for st in self.stats.values():
            if st.life > st.longest:
                st.longest = st.life
            st.minutes = self.seconds / 60.0
            if defenders_won and st.team == 0:
                st.defended = 1

    # ---- the game's totals ------------------------------------------------------------

    def add(self, other):
        """other's counts (a round) into this one (the game)."""
        self.mode = other.mode
        self.seconds += other.seconds
        for s, o in other.stats.items():
            st = self.player(s, o.name, o.team)
            for f in Stat.FIELDS:
                if f == "longest":
                    st.longest = max(st.longest, o.longest)
                else:
                    setattr(st, f, getattr(st, f) + getattr(o, f))
            for v, n in o.victims.items():
                st.victims[v] = st.victims.get(v, 0) + n
            for v, n in o.killed_by.items():
                st.killed_by[v] = st.killed_by.get(v, 0) + n
            if o.last_by is not None:
                st.last_by = o.last_by

    # ---- the results ------------------------------------------------------------------

    def _awards(self, rng=None):
        """slot -> [award numbers]: the awards earned, taken in a random order (Brian: "randomly
        pick badges to be used"), each to the one with the most (ties: picked at random); if
        they already have MAX_AWARDS it passes to the runner-up, and so on down (build 210,
        Brian), as it does if it would clash with one they have (SHARPSHOOTER never with SPRAY
        AND PRAY or CAN'T HIT A BARN DOOR, build 215); then anyone with none gets the award they
        came closest to."""
        rng = rng or random
        sts = [self.stats[s] for s in sorted(self.stats)]
        guarded = duel.GUARDED[self.mode]
        rules = (       # award, value (more wins), qualifies
            (GRIM_REAPER, lambda s: s.kills, lambda s: s.kills > 0),
            (SITTING_DUCK, lambda s: s.slow_deaths, lambda s: s.slow_deaths > 0),
            (CANNON_FODDER, lambda s: s.deaths, lambda s: s.deaths > 0),
            (MISSILE_MAGNET, lambda s: s.missiles_taken, lambda s: s.missiles_taken > 0),
            (ECM_WIZARD, lambda s: s.ecm, lambda s: s.ecm > 0),
            (SHARPSHOOTER, lambda s: s.accuracy(), lambda s: s.shots() >= SHARP_SHOTS and s.hits > 0),
            (SPRAY, lambda s: s.misses(), lambda s: s.shots() >= SPRAY_SHOTS),
            (SURVIVOR, lambda s: s.longest, lambda s: s.longest > 0),
            (KAMIKAZE, lambda s: s.crashes, lambda s: s.crashes > 0),
            (PIRATE_HUNTER, lambda s: s.pirates, lambda s: s.pirates > 0),
            (FLAG_RUNNER, lambda s: s.captures, lambda s: s.captures > 0),
            (GUARDIAN, lambda s: s.guard, lambda s: guarded and s.guard > 0),
            (TRAITOR, lambda s: s.team_kills, lambda s: s.team_kills > 0),
            (GHOST, lambda s: s.alive, lambda s: s.taken == 0 and s.deaths == 0
             and s.alive >= GHOST_MIN),
            (MOSTLY_HARMLESS, lambda s: -s.kills, lambda s: s.alive > 0),
            (SLOTH, lambda s: -s.mean_speed(), lambda s: s.alive >= SLOTH_MIN),
            (MARATHON, lambda s: s.flown, lambda s: s.flown > 0),
            (BARN_DOOR, lambda s: -s.accuracy(), lambda s: s.shots() >= SPRAY_SHOTS),
        )
        out = {s.slot: [] for s in sts}
        clash = {SHARPSHOOTER: (SPRAY, BARN_DOOR), SPRAY: (SHARPSHOOTER,),
                 BARN_DOOR: (SHARPSHOOTER,)}     # never both: the best aim and the worst (build 215)

        def room(s, award):
            mine = out[s.slot]
            return len(mine) < MAX_AWARDS and not any(a in mine for a in clash.get(award, ()))

        near = {s.slot: [] for s in sts}    # (place, random order, award): the next best
        rules = list(rules)
        rng.shuffle(rules)
        for order, (award, value, ok) in enumerate(rules):
            who = [s for s in sts if ok(s)]
            if not who:
                continue
            tie = {s.slot: rng.random() for s in who}
            ranked = sorted(who, key=lambda s: (-value(s), tie[s.slot]))
            winner = next((s for s in ranked if room(s, award)), None)
            if winner is not None:
                out[winner.slot].append(award)
            for place, s in enumerate(ranked):
                if s is not winner:
                    near[s.slot].append((place, order, award))
        for s in sts:
            if not out[s.slot] and near[s.slot]:
                out[s.slot].append(min(near[s.slot])[2])
        return out

    def nemesis(self, slot):
        """(name, times): the player who destroyed this one most (a tie: who did it last, else
        the lower slot); None if none did, and in the co-op modes (build 218: real players, in
        player against player games only)."""
        st = self.stats.get(slot)
        if st is None or not st.killed_by or duel.COOPED[self.mode]:
            return None
        most = max(st.killed_by.values())
        top = sorted(k for k, n in st.killed_by.items() if n == most)
        who = st.last_by if st.last_by in top else top[0]
        k = self.stats.get(who)
        return (k.name if k is not None else "?"), most

    def results(self, rng=None):
        """One Line a player, the highest score first (ties: more kills, then the slot).
        rng: the random order the awards are picked in (tests give a seeded one)."""
        order = sorted(self.stats)
        aw = self._awards(rng)
        lines = [Line(self.stats[s], aw[s], order, self.nemesis(s)) for s in order]
        lines.sort(key=lambda l: (-l.points, -l.kills, l.slot))
        return lines
