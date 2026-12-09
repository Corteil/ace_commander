"""Each kind of device's multiplayer flight controls, for the screens that show them
(Brian, 2026-12-08): the key pages in the lobby
on the server's output between games (server_view.py), and the PLAYER page of a party on
the Pi (run.py gives the game PI_KEYS through config.player_keys).

Taken from the printed key guides (tools/make_key_guide.py): change both together.
"""

ACTIONS = ("STEER", "FIRE", "MISSILE", "SPEED + / -", "E.C.M.", "VIEWS")

# (heading, devices (duel.DEV_*), a line per action)
CONTROLS = (
    ("BADGE", (0,), ("JOYSTICK (OR TILT)", "C / PRESS JOYSTICK", "D", "F / E", "B",
                     "MENU: VIEW")),
    ("TUFTY + PAD", (1,), ("D-PAD", "A", "B", "X / Y", "-", "PAUSE MENU")),
    ("PI / COMPUTER", (2, 4), ("W S A D / ARROWS", "SPACE", "M", "+ / -", "R", "1-4, V")),
    ("  GAME PAD", (2, 4), ("RIGHT STICK", "RT", "LT", "LEFT STICK", "LB", "D-PAD")),
    ("CARDPUTERZERO", (3,), ("W S A D", "SPACE", "M", "+ / -", "R", "1-4, V")),
)


def groups(devices=None):
    """CONTROLS' entries for these devices (duel.DEV_*); all of them if none are known."""
    devs = set(devices or ())
    out = [c for c in CONTROLS if not devs or devs & set(c[1])]
    return out or list(CONTROLS)


def pages(devices=None):
    """A page per kind of device: (title, [(column heading, lines)]); a game pad goes
    beside the keyboard on its device's page."""
    out = []
    for name, devs, lines in groups(devices):
        if name.startswith(" ") and out:            # (a second column of the page before)
            out[-1][1].append((name.strip(), lines))
        else:
            out.append((name.strip(), [("KEYS" if name.startswith("PI") else "", lines)]))
    return out


# the Pi's own, for its PLAYER page: [(column heading, [(action, keys)])]
PI_KEYS = [("KEYBOARD", list(zip(ACTIONS, CONTROLS[2][2]))),
           ("GAME PAD", list(zip(ACTIONS, CONTROLS[3][2])))]
