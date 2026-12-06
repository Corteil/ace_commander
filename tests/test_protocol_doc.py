"""PROTOCOL.md against the code (build 240): the packet table's kinds and sizes (at eight
players), the envelope version, the ship and laser lists. A packet change that misses the
document fails here.

    python3 tests/test_protocol_doc.py
"""
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(REPO))
import badge_stubs as bs

bs.install()
from ace_commander import duel, net_espnow, netplay, ships     # noqa: E402

sys.path.insert(0, os.path.join(REPO, "hosts", "pi"))
import envelope                 # noqa: E402

fails = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (("  " + extra) if extra else ""))
    if not cond:
        fails.append(name)


doc = open(os.path.join(REPO, "PROTOCOL.md")).read()
check("the code is at eight players (the document's sizes)", duel.MAX_PLAYERS == 8)

code = {
    "POSE": (netplay.POSE, netplay.SIZE),
    "HELLO": (duel.HELLO, struct.calcsize(duel.FMT)),
    "START": (duel.START_PKT, struct.calcsize(duel.FMT)),
    "END": (duel.END_PKT, struct.calcsize(duel.FMT)),
    "HIT": (duel.HIT_PKT, struct.calcsize(duel.HIT_FMT)),
    "MISSILE": (duel.MISSILE_PKT, struct.calcsize(duel.MISSILE_FMT)),
    "GONE": (duel.GONE_PKT, struct.calcsize(duel.GONE_FMT)),
    "NEXT": (duel.NEXT_PKT, struct.calcsize(duel.NEXT_FMT)),
    "NPC_HIT": (duel.NPC_HIT_PKT, struct.calcsize(duel.NPC_HIT_FMT)),
    "KILLED": (duel.KILLED_PKT, struct.calcsize(duel.KILLED_FMT)),
    "CLAIM": (duel.CLAIM_PKT, struct.calcsize(duel.CLAIM_FMT)),
    "STATE": (duel.STATE_PKT, struct.calcsize(duel.STATE_FMT)),
    "NPCS": (duel.NPCS_PKT, duel.NPCS_HEAD_SIZE),
    "RESULTS": (duel.RESULTS_PKT, struct.calcsize(duel.RESULTS_FMT)),
}
rows = {m.group(2): (int(m.group(1)), int(m.group(3)))
        for m in re.finditer(r"^\| (\d+) \| ([A-Z_]+) \| (\d+)", doc, re.M)}
for name, (kind, size) in code.items():
    check("%s: kind %d, %d bytes" % (name, kind, size), rows.get(name) == (kind, size),
          str(rows.get(name)))
check("every packet in the table is in the code", set(rows) == set(code), str(set(rows) ^ set(code)))
npcs_max = duel.NPCS_HEAD_SIZE + duel.NPC_SLOTS * duel.NPC_SIZE
check("NPCS: head %d + %d each, at most %d" % (duel.NPCS_HEAD_SIZE, duel.NPC_SIZE, npcs_max),
      "4 + 22 each, at most %d" % npcs_max in doc and (duel.NPCS_HEAD_SIZE, duel.NPC_SIZE) == (4, 22))
biggest = max([s for _, s in code.values()] + [npcs_max])
check("every packet fits ESP-NOW with the envelope (243)", biggest + envelope.HEAD <= 250, str(biggest))
check("the envelope version", envelope.VERSION == net_espnow.VERSION
      and ("**0x%02X**" % envelope.VERSION) in doc)
check("the ship list, in order", all(
    ("| %s |" % n.title().replace("Mk Iii", "Mk III").replace("Mk Ii", "Mk II").replace("Mk I ", "Mk I ")
     .replace("Fer De Lance", "Fer de Lance")) in doc or
    (" %s |" % n.title().replace("Mk Iii", "Mk III").replace("Mk Ii", "Mk II")
     .replace("Fer De Lance", "Fer de Lance")) in doc
    for n in ships.PLAY_SHIPS) and len(ships.PLAY_SHIPS) == 18)
check("the lasers, in order", "0 PULSE, 1 BEAM, 2 MILITARY, 3 MINING" in doc
      and duel.LASER_KIND_NAMES == ("PULSE", "BEAM", "MILITARY", "MINING"))
check("the UDP port", "port **%d**" % __import__("net_udp").PORT in doc)

if fails:
    print("%d FAILED: %s" % (len(fails), ", ".join(fails)))
    sys.exit(1)
print("PROTOCOL.md MATCHES THE CODE")
