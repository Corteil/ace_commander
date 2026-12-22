"""Trims the game's modules down to combat practice for the PicoSystem, whose whole heap is
204 KB (the RP2040 has no spare RAM). Used by build_picosystem.py, on a PC only.

The game's source isn't changed or copied by hand: each module is cut afresh from the repo's
own when the build is made. A function stays if something that stays names it, starting from
ROOTS; CUT names the ones whose every call is behind a test that is never true in practice
(a star system, a docking computer, another player, a view that isn't the front, an asteroid
field), so nothing they alone use stays either. Module-level names nothing left uses go too.
tests/test_picosystem.py plays the result, and checks a CUT function is never asked for.
"""
import ast

ROOTS = {
    "game": ("Game", "reset", "step", "set_level", "set_ship", "energy_bomb"),
    "cockpit": ("draw_world", "draw_ship", "_Show", "hostile", "LASER_COLOURS"),
    "ships": ("fit_play", "play_ship", "PLAY_SHIPS", "flight"),
    "letters": ("draw_name",),
    "rules": ("GameRules",),
    "layout": ("Layout", "BADGE", "view", "hud", "done"),
    "config": ("wire_min", "rock_wire", "rock_fills", "perf_log", "layout"),
}
CUT = {
    "game": (
        # a star system (Game.space): encounters, the station, police and the law
        "Space", "_space", "_encounters", "_autopilot", "_near", "_massed", "_blocker", "_rot3",
        "_hit_station", "anger_station", "_crime", "_pick_prey",
        # other views than the front, a host's yaw stick
        "_into_view", "_yaw",
        # Capture Flag's rocks, the convoy, splinters (only a mining laser makes them)
        "hidden", "_rock_hit", "_ball", "_solid", "_splinters",
    ),
    "cockpit": (
        "_draw_space", "_my_ship", "chase_back", "_chase_shift", "_far_beam", "_draw_field",
        "_fill_hull", "_fill_band", "_draw_cut", "text", "_streak_tail", "_far",
    ),
}


def _named(node):
    """Every name node uses (a variable, an attribute or a string: getattr's)."""
    out = set()
    for x in ast.walk(node):
        if isinstance(x, ast.Attribute):
            out.add(x.attr)
        elif isinstance(x, ast.Name):
            out.add(x.id)
        elif isinstance(x, ast.Constant) and isinstance(x.value, str) and x.value.isidentifier():
            out.add(x.value)
    return out


def _parts(tree):
    """[(name, node, class or None)] for what may go: functions, methods, classes and
    plain module-level assignments."""
    out = []
    for n in tree.body:
        if isinstance(n, ast.FunctionDef):
            out.append((n.name, n, None))
        elif isinstance(n, ast.ClassDef):
            out.append((n.name, n, None))
            for m in n.body:
                if isinstance(m, ast.FunctionDef) and not m.name.startswith("__"):
                    out.append((m.name, m, n))
        elif isinstance(n, ast.Assign) and all(isinstance(t, ast.Name) for t in n.targets):
            for t in n.targets:
                out.append((t.id, n, None))
    return out


def _uses(node, cls):
    """The names a part needs: for a class, not its removable methods' (they stand alone)."""
    if isinstance(node, ast.ClassDef):
        out = set()
        for m in node.body:
            if not (isinstance(m, ast.FunctionDef) and not m.name.startswith("__")):
                out |= _named(m)
        for b in node.bases:
            out |= _named(b)
        return out
    if isinstance(node, ast.Assign):
        return _named(node.value)
    return _named(node)


def trim(source, name):
    """(the trimmed source of module `name`, the names dropped)."""
    if name not in ROOTS:
        return source, []
    cut = set(CUT.get(name, ()))
    tree = ast.parse(source)
    parts = _parts(tree)
    known = set(p[0] for p in parts)
    gone = cut - known
    if gone:
        raise ValueError("%s.py no longer has %s: see trim.CUT" % (name, ", ".join(sorted(gone))))
    fixed = [n for n in tree.body if not any(n is p[1] for p in parts)]
    todo = set(ROOTS[name])
    missing = todo - known
    if missing:
        raise ValueError("%s.py no longer has %s: see trim.ROOTS" % (name, ", ".join(sorted(missing))))
    for n in fixed:
        todo |= _named(n) & known
    keep = set()
    while todo:
        x = todo.pop()
        if x in keep or x in cut:
            continue
        keep.add(x)
        for pn, node, cls in parts:
            if pn == x:
                if cls is not None:
                    todo.add(cls.name)
                todo |= (_uses(node, cls) & known) - keep
    lines = source.split("\n")
    dropped = []
    drop = set()
    for pn, node, cls in parts:
        if isinstance(node, ast.Assign):
            if any(t.id in keep for t in node.targets):
                continue
        elif pn in keep and (cls is None or cls.name in keep):
            continue
        dropped.append(pn)
        first = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", ())])
        drop.update(range(first - 1, node.end_lineno))
    text = "\n".join(l for i, l in enumerate(lines) if i not in drop)
    # what is left as an empty class or block would not compile: say so here
    ast.parse(text)
    return text, sorted(set(dropped))


def missing(sources, dropped):
    """[(module, name)]: attributes the trimmed modules and the host's use that were dropped
    from another module, other than CUT's. sources: {module: text}, dropped: {module: names}."""
    out = []
    for name in sources:
        used = set(x.attr for x in ast.walk(ast.parse(sources[name])) if isinstance(x, ast.Attribute))
        for other in dropped:
            for n in sorted(used & set(dropped[other]) - set(CUT.get(other, ()))):
                out.append((name, other + "." + n))
    return out
