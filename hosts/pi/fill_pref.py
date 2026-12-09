"""The Pi's SHIP FILL setting (build 247): what a ship's hiding fill is, BLACK as ever or DIM
(a quarter of the ship's own colour), kept in pi.json next to the layout, full screen and HD.
The game (OPTIONS > DISPLAY > SHIP FILL), the server, the spectator, the desk and replays
all use it; T switches it in the views and --fill sets it from the shortcut. A dim fill hides
what is behind just as black does: the same polygon, only its colour changes."""
import json
import os

NAMES = ("BLACK", "DIM")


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


def is_dim(d=None):
    return read(d).get("fill") == "dim"


def apply(ck, dim):
    """Set the cockpit's fill: dim True / False."""
    ck.FILL_TINT = ck.FILL_DIM if dim else 0.0


def is_on(ck):
    return ck.FILL_TINT > 0


def toggle(ck, d=None):
    """Switch BLACK / DIM, keep it; returns whether it is dim now."""
    dim = not is_on(ck)
    apply(ck, dim)
    update(d, fill="dim" if dim else "black")
    return dim


def label(ck):
    return "SHIP FILL: " + NAMES[1 if is_on(ck) else 0]
