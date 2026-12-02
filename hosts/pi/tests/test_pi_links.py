"""The Pi's multiplayer links (links_pi.py, Brian 2026-12-01): the flags say what is on
at the start (--bridge BADGES, --duel NETWORK), the lobby switches them, the last one
can't go off, and calling opens the right link (stand-in transports here).

    python3 hosts/pi/tests/test_pi_links.py
"""
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (("  " + extra) if extra else ""))
    if not cond:
        fails.append(name)


made = []


class Fake:
    def __init__(self, kind, arg):
        self.kind, self.arg, self.closed = kind, arg, False
        made.append(self)

    def close(self):
        self.closed = True


def module(name, **kw):
    m = types.ModuleType(name)
    m.__dict__.update(kw)
    sys.modules[name] = m


fail_udp = []


def udp(port):
    if fail_udp:
        raise OSError("port in use")
    return Fake("udp", port)


module("net_bridge", Link=lambda dev: Fake("bridge", dev))
module("net_udp", Link=udp)
module("net_relay", Link=lambda a, b: ("relay", a, b))

import links_pi     # noqa: E402
import run          # noqa: E402

check("no flags: no radio (no MULTIPLAYER)", run.radio_maker(None, None) is None)
L = run.radio_maker(None, 47001)
check("--duel: NETWORK on, BADGES off", L.rows() == [("BADGES", False), ("NETWORK", True)])
check("... opens UDP on its port", L().kind == "udp" and made[-1].arg == 47001)
check("the last one on can't go off", not L.toggle(links_pi.NETWORK) and L.on == [False, True])
check("BADGES on", L.toggle(links_pi.BADGES) and L.on == [True, True])
r = L()
check("both: relayed, the link badge found by itself", r[0] == "relay" and r[1].kind == "bridge"
      and r[1].arg == "auto" and r[2].kind == "udp")
check("NETWORK off", L.toggle(links_pi.NETWORK) and L().kind == "bridge")
L = run.radio_maker("/dev/ttyACM1", None)
check("--bridge DEVICE: BADGES on, that device", L.on == [True, False] and L().arg == "/dev/ttyACM1")
L.toggle(links_pi.NETWORK)
check("NETWORK turned on without --duel: the usual port",
      L()[2].arg == links_pi.DUEL_PORT)
fail_udp.append(1)
n = len(made)
try:
    L()
    ok = False
except OSError:
    ok = True
check("both, the network fails: the link badge's link closed again", ok and made[n].closed)

print()
if fails:
    print("%d FAILED: %s" % (len(fails), ", ".join(fails)))
    sys.exit(1)
print("ALL PI LINKS TESTS PASSED")
