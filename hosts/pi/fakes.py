"""Fake players (build 186; Brian, 2026-12-01, asking how many players the game could take):
N players run here, each the game's own multiplayer code (duel.Duel and a Game) flown by a
simple pilot, to try bigger games without that many badges or computers.

    python3 hosts/pi/fakes.py -n 6                 # six fakes on the network (UDP, --duel)
    python3 hosts/pi/fakes.py -n 6 --join SERVER   # join the game hosted by SERVER
    python3 hosts/pi/fakes.py -n 7 --players 8 --device pi5   # seven, as Raspberry Pi 5s
    python3 hosts/pi/fakes.py -n 4 --host FFA      # the first fake hosts FREE FOR ALL and
                                                   # starts when 4 have joined (badges too)
    python3 hosts/pi/fakes.py -n 4 --bridge        # over the link badge, among the badges
    python3 hosts/pi/fakes.py -n 8 --players 8 --host FFA   # eight players (no badges:
                                                   # every computer in it needs --players 8)

The pilot: the nearest enemy (a player, or one of the host's pirates) rolled to the top of
the view, the nose pulled up to it, the laser fired when it is in the sights; cruise at
half speed. Any ship (a friend too) nearer than BREAK_R: it turns away from it at full
throttle, not firing, until it is BREAK_END off, so the fakes don't clump (Brian). Destroyed, it comes back as any player does. After a game it goes back to the
lobby and joins again. Every REPORT_EVERY seconds it prints what it sees: packets a second
out and in, the loop's time, each fake's state.

Over UDP each fake has its own socket (a broadcast reaches them all). Over the link badge
they share it (Mux): each sends in its own envelope id, and hears the others' here too,
since the radio doesn't hand our own packets back.
"""
import argparse
import importlib
import math
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
PKG = os.path.basename(REPO)
for _p in (HERE, os.path.dirname(REPO)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

REPORT_EVERY = 5.0
HZ = 30                     # pilot frames a second (the badges run ~25-50)
FIRE_CONE = 0.06            # fire when the target is this close to the nose (radians)
FIRE_RANGE = 3000.0
STEER = 2.5                 # control per radian off
CRUISE = 0.5                # throttle while hunting
TURN_SLOW = 0.7             # further off the nose than this: slow down to turn tighter
BREAK_R = 600.0             # a ship nearer than this: turn away from it (ramming: ~200)
BREAK_END = 1500.0          # ... until it is this far off
NAMES = ("ALFA", "BRAVO", "CHARLIE", "DELTA", "ECHO", "FOXTROT", "GOLF", "HOTEL",
         "INDIA", "JULIETT", "KILO", "LIMA", "MIKE", "NOVEMBER", "OSCAR", "PAPA")


DEVICES = {"badge": 0, "tufty": 1, "pi4": 2, "zero": 3, "pi5": 4}   # duel.DEV_*


def load(players=4, device=0):
    """The game's modules (the badge stand-ins first, as the tests do: no firmware here),
    with config.max_players set first (the packets' sizes follow it)."""
    import importlib.util
    sys.path.insert(0, os.path.join(REPO, "tests"))
    import badge_stubs
    badge_stubs.install()
    if PKG not in sys.modules:
        spec = importlib.util.find_spec(PKG)
        pkg = importlib.util.module_from_spec(spec)
        sys.modules[PKG] = pkg
        config = importlib.import_module(PKG + ".config")
        config.max_players = players
        config.device_type = device     # what the fakes say they are (lobby tags, fields)
        spec.loader.exec_module(pkg)
    pkg = sys.modules[PKG]
    return (pkg, importlib.import_module(PKG + ".duel"), importlib.import_module(PKG + ".game"),
            importlib.import_module(PKG + ".rules"))


def _clamp(v):
    return -1.0 if v < -1.0 else (1.0 if v > 1.0 else v)


def _aim(x, y, z, k):
    """(pitch, roll, off) to bring the point (x, y, z), in our view, onto the nose: rolled
    to the top, then the nose pulled up to it; off = how far off the nose (radians)."""
    roll = _clamp(STEER * k * math.atan2(x, y if (y or x) else 1.0))   # the point to the top
    off = math.atan2(math.hypot(x, y), z)       # how far off the nose
    pitch = _clamp(STEER * k * off) if abs(math.atan2(x, y)) < 0.6 or off > 1.2 else 0.0
    pitch *= min(1.0, k)                        # (some pull less hard)
    return pitch, roll, off


def pilot(g, k=1.0, mem=None):
    """(pitch, roll, throttle, fire) for Game g: at the nearest enemy, as described above.
    k: this pilot's own touch (0.7-1.3): how hard it turns and how fast it cruises, so two
    fakes don't chase each other round the same circle for ever; it slows in a hard turn
    (a tighter circle) to get inside the other's. mem: a dict kept between calls (a Fake's
    own) for the ship it is turning away from; without it, it breaks off only inside BREAK_R."""
    best, t = None, None
    near, n = None, None
    for o in g.objs:
        if o.dead or o.kind not in ("player", "ship", "npc"):
            continue
        d = o.x * o.x + o.y * o.y + o.z * o.z
        if near is None or d < near:
            near, n = d, o
        if getattr(o, "friend", False):
            continue
        if best is None or d < best:
            best, t = d, o
    away = mem.get("away") if mem is not None else None
    if away is not None and (away.dead or away not in g.objs
                             or away.x * away.x + away.y * away.y + away.z * away.z
                             > BREAK_END * BREAK_END):
        away = None
    if away is None and n is not None and near < BREAK_R * BREAK_R:
        away = n
    if mem is not None:
        mem["away"] = away
    if away is not None:                        # too close: the opposite way, flat out
        pitch, roll, off = _aim(-away.x, -away.y, -away.z, k)
        return pitch, roll, 1.0, False
    if t is None:
        return 0.0, 0.3, CRUISE, False          # nobody about: a slow turn
    pitch, roll, off = _aim(t.x, t.y, t.z, k)
    fire = off < FIRE_CONE and t.z < FIRE_RANGE and t.z > 0
    throttle = -1.0 if off > TURN_SLOW else min(1.0, CRUISE * k)
    return pitch, roll, throttle, fire


class Mux:
    """One link (the link badge), several players: each its own envelope id; what one sends
    is heard by the others here too (the radio doesn't hand back our own)."""

    def __init__(self, link, envelope):
        self.link = link
        self.envelope = envelope
        self.subs = []
        self.outside = 0            # packets heard from radios that aren't ours (badges)
        self.sent = 0

    def sub(self):
        s = _Sub(self, os.urandom(self.envelope.ID_LEN))
        self.subs.append(s)
        return s

    def pump(self):
        while True:
            who, msg = self.link.recv()
            if msg is None:
                return
            if not any(bytes(who) == s.id for s in self.subs):
                self.outside += 1
            for s in self.subs:
                if bytes(who) != s.id:
                    s.inbox.append((bytes(who), bytes(msg)))

    def send(self, sub, msg):
        self.sent += 1
        self.link.send_raw(self.envelope.wrap(sub.id, msg))
        for s in self.subs:
            if s is not sub:
                s.inbox.append((sub.id, bytes(msg)))


class _Sub:
    def __init__(self, mux, ident):
        self.mux, self.id, self.inbox = mux, ident, []

    def send(self, msg):
        self.mux.send(self, msg)

    def recv(self):
        self.mux.pump()
        return self.inbox.pop(0) if self.inbox else (None, None)


class Counted:
    """A link that counts packets out and in (the report)."""

    def __init__(self, link):
        self.link, self.id = link, link.id
        self.out = self.inn = 0

    def send(self, msg):
        self.out += 1
        self.link.send(msg)

    def recv(self):
        who, msg = self.link.recv()
        if msg is not None:
            self.inn += 1
        return who, msg


class Fake:
    """One fake player: lobby (join), fly, back to the lobby, join again."""

    def __init__(self, mods, link, name, colour, join=None, host_mode=None, start_at=0):
        self.pkg, self.duel_m, self.game_m, self.rules_m = mods
        self.link = Counted(link)
        self.d = self.duel_m.Duel(self.link, name, colour, colour)
        self.join_name = join
        self.host_mode = host_mode
        self.start_at = start_at        # hosting: start when this many players are in
        self.g = None
        self.touch = random.uniform(0.7, 1.3)   # this pilot's own (pilot's k)
        self.mem = {}           # the pilot's own (the ship it is turning away from)
        if host_mode is not None:
            self.d.host(host_mode)

    def watch(self):
        """--verbose: print every laser hit this fake takes (and from whom) and every kill
        its game hears of, with names, to check scoring."""
        d, duel = self.d, self.duel_m
        import struct
        hear, killed = d._hear_game, d._killed

        def _hear_game(host, kind, msg):
            if kind == duel.HIT_PKT and d.flying and len(msg) >= struct.calcsize(duel.HIT_FMT):
                _, _, to, src, dmg = struct.unpack_from(duel.HIT_FMT, msg, 0)
                p = d.by_id.get(bytes(host))
                if to == d.slot:
                    print("  HIT  %s took %.1f from %s (slot %s, says src %d)" % (
                        d.name, dmg / 16.0, p.name if p else "?", p.slot if p else "?", src), flush=True)
            return hear(host, kind, msg)

        def _killed(victim, by):
            if d.hosting():
                print("  KILL %s (slot %d) by %s (slot %s)  scores before %s" % (
                    d._name(victim), victim, d._name(by) if by < duel.MAX_SLOTS else
                    ("PIRATES" if by == duel.NPC_SRC else "NOBODY"), by,
                    d.scores[:1 + len(d.roster)]), flush=True)
            return killed(victim, by)

        d._hear_game, d._killed = _hear_game, _killed

    def state(self):
        d = self.d
        if d.flying:
            return "FLYING slot %d%s" % (d.slot, " (counting)" if d.frozen() else "")
        return ("HOSTING %d/%d" % (1 + len(d.guests), self.start_at) if d.role == self.duel_m.HOST
                else "JOINING" if d.role == self.duel_m.JOIN else "LOBBY")

    def step(self, dt):
        d = self.d
        if not d.flying:
            d.lobby_step(dt)
            if d.go:                    # START: fly
                g = self.g = self.game_m.Game(self.pkg.ace.SHIPS)
                g.rules = self.rules_m.GameRules(False)
                d.start(g)
                return
            if self.host_mode is not None:
                if d.role != self.duel_m.HOST:
                    d.host(self.host_mode)
                elif 1 + len(d.guests) >= self.start_at and d.can_start()[0]:
                    d.start_game()
            elif d.role == self.duel_m.LOBBY:
                hs = [p for p in d.hosts() if self.join_name in (None, p.name)]
                if hs:
                    d.join(hs[0])
            elif d.role == self.duel_m.JOIN and (d.host_p is None or d.host_p.t >= self.duel_m.GONE):
                d.leave()               # the host went: look again
            return
        g = self.g
        pitch, roll, throttle, fire = (0.0, 0.0, 0.0, False) if d.frozen() else pilot(g, self.touch, self.mem)
        g.step(dt, pitch, roll, throttle, fire, False)
        d.flight_step(g, dt)
        if d.ended is not None:         # the game is over for us: the lobby again
            print("%s: %s" % (d.name, d.ended), flush=True)
            d.stop(g)
            self.g = None


def make_links(args, n, envelope):
    """n links: UDP sockets, or n players on the one link badge."""
    if args.bridge:
        import net_bridge
        mux = Mux(net_bridge.Link(args.bridge), envelope)
        return [mux.sub() for _ in range(n)], mux
    import net_udp
    return [net_udp.Link(args.duel) for _ in range(n)], None


def main(argv=None):
    ap = argparse.ArgumentParser(description="Fake players for Ace Commander multiplayer tests")
    ap.add_argument("-n", type=int, default=4, help="how many fake players (default 4)")
    ap.add_argument("--duel", type=int, nargs="?", const=47001, default=47001, metavar="PORT",
                    help="UDP port (the game's --duel; default 47001)")
    ap.add_argument("--bridge", metavar="DEVICE", nargs="?", const="auto", default=None,
                    help="through the link badge instead (among the badges)")
    ap.add_argument("--join", metavar="NAME", default=None,
                    help="join the game hosted by NAME (default: the first one found)")
    ap.add_argument("--host", metavar="MODE", default=None,
                    help="the first fake hosts this mode (FFA, TEAMS, DUEL...) and starts it")
    ap.add_argument("--start-at", type=int, default=0,
                    help="hosting: start when this many players are in (default: all the fakes)")
    ap.add_argument("--players", type=int, default=4,
                    help="players a game takes (default 4, as the badges); every computer in the "
                         "game must use the same (run.py --players)")
    ap.add_argument("--device", choices=sorted(DEVICES), default="badge",
                    help="the device the fakes say they are (default badge; pi5: Raspberry Pi 5)")
    ap.add_argument("--seconds", type=float, default=0, help="stop after this long (0: Ctrl-C)")
    ap.add_argument("--verbose", action="store_true",
                    help="print every hit a fake takes and every kill the host scores")
    args = ap.parse_args(argv)
    mods = load(args.players, DEVICES[args.device])
    duel = mods[1]
    import envelope
    links, real = make_links(args, args.n, envelope)
    host_mode = None
    if args.host:
        key = args.host.upper().replace("_", " ")
        alias = {"FFA": "FREE FOR ALL", "CTF": "CAPTURE FLAG"}
        names = list(duel.MODE_NAMES)
        host_mode = names.index(alias.get(key, key))
    fakes = []
    for i, link in enumerate(links):
        name = NAMES[i % len(NAMES)] + ("" if i < len(NAMES) else str(i // len(NAMES)))
        colour = random.choice((2, 3, 4, 5, 6, 8, 7, 1))
        hm = host_mode if i == 0 else None
        fakes.append(Fake(mods, link, name, colour, join=args.join if i else args.join,
                          host_mode=hm, start_at=args.start_at or args.n))
    if args.verbose:
        for f in fakes:
            f.watch()
    if host_mode is not None:           # the others join the first fake's game
        for f in fakes[1:]:
            f.join_name = fakes[0].d.name
    print("fakes: %d on %s%s" % (args.n, "the link badge" if args.bridge else "UDP %d" % args.duel,
                                 (", hosting " + duel.MODE_NAMES[host_mode]) if host_mode is not None
                                 else ""), flush=True)
    dt = 1.0 / HZ
    t0 = time.monotonic()
    last = t0
    busy = 0.0
    frames = 0
    try:
        while True:
            a = time.monotonic()
            for f in fakes:
                f.step(dt)
            b = time.monotonic()
            busy += b - a
            frames += 1
            if b - last >= REPORT_EVERY:
                span = b - last
                out = sum(f.link.out for f in fakes)
                inn = sum(f.link.inn for f in fakes)
                print("%5.0fs  out %4.0f/s  in %5.0f/s (all fakes)  loop %4.1f ms  %s" % (
                    b - t0, out / span, inn / span, 1000.0 * busy / max(1, frames),
                    "  ".join("%s:%s" % (f.d.name, f.state()) for f in fakes)), flush=True)
                if real is not None:        # over the link badge: what it carries
                    print("        link badge: sent %.0f/s to the radio, heard %.0f/s from badges" % (
                        real.sent / span, real.outside / span), flush=True)
                    real.sent = real.outside = 0
                h = fakes[0].d
                if h.flying and h.hosting():     # the host's score
                    print("        scores %s  match %d" % (
                        " ".join(str(x) for x in h.scores[:1 + len(h.roster)]), h.match + 1), flush=True)
                for f in fakes:
                    f.link.out = f.link.inn = 0
                last, busy, frames = b, 0.0, 0
            if args.seconds and b - t0 >= args.seconds:
                break
            left = dt - (time.monotonic() - a)
            if left > 0:
                time.sleep(left)
    except KeyboardInterrupt:
        pass
    for f in fakes:
        if f.d.flying:
            f.d.stop(f.g)
    for link in links:
        close = getattr(link, "close", None)
        if close is not None:
            close()
    if real is not None:
        real.link.close()


if __name__ == "__main__":
    main()
