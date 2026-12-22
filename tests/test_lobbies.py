"""Every multiplayer lobby page (build 279): no text over other text or off the round screen."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_lobbies as rl

if __name__ == "__main__":
    # the check itself: it finds an overlap and a corner off the screen
    assert rl.faults([("A", 0, 0, 20, 10), ("B", 10, 2, 30, 12)]) == ["OVERLAP: A | B"]
    assert rl.faults([("A", 90, 90, 100, 100)]) and not rl.faults([("A", 0, 0, 20, 10), ("B", 0, 12, 20, 20)])
    got = rl.all_pages()
    assert len(got) == 448, len(got)
    bad = [(name, f) for name, _, f in got if f]
    for name, f in bad:
        print(name, "; ".join(f))
    assert not bad, "%d pages with faults" % len(bad)
    print("ALL LOBBY PAGES CLEAR (%d)" % len(got))
