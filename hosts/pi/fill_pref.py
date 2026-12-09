"""The Pi's SHIP FILL setting (builds 247, 248): whether ships hide what is behind them, and
with what. BLACK: every ship, rock, station and ring (as a band, its hole stays see-through)
is filled black under its lines; DIM: the same, in a quarter of its own colour; OFF: the
badges' rules (fills only where something is covered). Kept in pi.json next to the layout,
full screen and HD. The game (OPTIONS > DISPLAY > SHIP FILL), the server, the spectator, the
desk and replays all use it; T switches it in the views and --fill sets it from a shortcut.
A dim fill hides what is behind just as black does: the same polygon, only its colour."""
import json
import os

MODES = ("black", "dim", "off")


def data_dir():
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, "ace_commander")


def _file(d):
    return os.path.join(d or data_dir(), "pi.json")


def read(d=None):
    try:
        with open(_file(d)) as f:
            p = json.load(f)
        return p if isinstance(p, dict) else {}
    except (OSError, ValueError):
        return {}


def update(d=None, **kw):
    """Merge kw into pi.json, keeping the other settings."""
    p = read(d)
    p.update(kw)
    try:
        os.makedirs(os.path.dirname(_file(d)), exist_ok=True)
        with open(_file(d), "w") as f:
            json.dump(p, f)
    except OSError:
        pass


def mode_in(prefs):
    """The kept mode in a pi.json's settings (black if none, or not one of MODES)."""
    m = prefs.get("fill") if prefs else None
    return m if m in MODES else "black"


def read_mode(d=None):
    return mode_in(read(d))


def apply(ck, mode):
    """Set the cockpit's fills for a mode."""
    if mode not in MODES:
        mode = "black"
    on = mode != "off"
    ck.SOLID_SHIPS = on
    ck.FILL_RINGS = on
    ck.FILL_SMALL_ROCKS = on
    ck.FILL_TINT = ck.FILL_DIM if mode == "dim" else 0.0


def mode(ck):
    if not ck.SOLID_SHIPS:
        return "off"
    return "dim" if ck.FILL_TINT > 0 else "black"


def toggle(ck, d=None):
    """BLACK -> DIM -> OFF -> BLACK; kept. Returns the new mode."""
    m = MODES[(MODES.index(mode(ck)) + 1) % len(MODES)]
    apply(ck, m)
    update(d, fill=m)
    return m


def label(ck):
    return "SHIP FILL: " + mode(ck).upper()
