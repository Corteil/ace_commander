"""The results on the server's screen (build 208, plans/MULTIPLAYER_EXTRAS.md): the table
of players (kills, deaths, K/D, the match score, the Elite rating, awards), the kill table
(who destroyed whom) and each award with who won it. Drawn over the views when a round
ends, and on its own after the game. Pi and PC only."""
import importlib

import spectate
import tally

cockpit = importlib.import_module(spectate.PKG + ".cockpit")

PANEL = (0, 0, 0, 0.88)     # the panel behind the results (over the views)
ROW = 12                    # a player's line
AWARD_ROW = 10              # and their awards under it
AWARD_RGB = (1.0, 0.8, 0.3)
WIN_RGB = cockpit.YELLOW
CHAR_W8 = 4.6               # a size-8 letter's width (game pixels), near enough to wrap by


def _wrap(words, room):
    """Award names joined into lines of at most room characters."""
    out, line = [], ""
    for wd in words:
        t = (line + "   " + wd) if line else wd
        if line and len(t) > room:
            out.append(line)
            t = wd
        line = t
    if line:
        out.append(line)
    return out


def _short(s, n):
    return s if len(s) <= n else s[:n - 1] + "."


GAP = 9                     # between columns (game pixels)
K_MIN = 0.6                 # the smallest the panel shrinks to fit (build 255)


def _width(ctx, s, size):
    """s's width in game pixels at size: measured with the window's font when the ctx can
    (ctx_pygame), else a letter's width near enough."""
    font = getattr(ctx, "_font", None)
    if font is not None:
        try:
            px = max(6, int(size * ctx.s * getattr(ctx, "text_k", 1.0)))
            return font(px).size(str(s))[0] / float(ctx.s)
        except Exception:
            pass
    return len(str(s)) * CHAR_W8 / 8.0 * size


def _columns(ctx, heads, rows, sizes, head_size, x0):
    """Each column's x so none runs into the next (build 255: Brian, the scores ran over
    each other): heads [(name, align)], rows [[text]], sizes [size per column]. Returns
    ([x], the width used); x is where the text starts (align -1), its middle (0) or end (1)."""
    xs, x = [], x0
    for j, (name, align) in enumerate(heads):
        cw = max([_width(ctx, name, head_size)] + [_width(ctx, r[j], sizes[j]) for r in rows])
        xs.append(x if align < 0 else (x + cw / 2.0 if align == 0 else x + cw))
        x += cw + GAP
    return xs, x - GAP - x0


def draw_results(ctx, lines, title, hw, hh, rgb_of=None, number=None, foot=None):
    """lines: [tally.Line], the best first. rgb_of(slot): a player's colour; number(slot):
    their number as shown (the kill table's columns). In hw x hh game pixels round the
    middle. Build 255: laid out by the text's own widths, and everything shrinks (to
    K_MIN) so the kill table fits under eight players with their awards."""
    ctx.rgba(*PANEL).rectangle(-hw, -hh, 2 * hw, 2 * hh).fill()
    if not lines:
        cockpit.text(ctx, title, 0, -hh + 14, 15, WIN_RGB)
        cockpit.text(ctx, "NOBODY PLAYED", 0, -hh + 32, 11, cockpit.GREY)
        return
    rgb_of = rgb_of or (lambda s: cockpit.WHITE)
    number = number or (lambda s: s + 1)
    w = 2 * hw - 20
    heads = [("PLAYER", -1), ("PIRATES" if getattr(lines[0], "coop", False) else "K", 0), ("D", 0), ("K/D", 0), ("SCORE", 0), ("RATING", -1),
             ("NEMESIS", -1)]
    rows = []
    for l in lines:
        nem = getattr(l, "nemesis", None)
        rows.append(["%d %s" % (number(l.slot), _short(l.name, 12)), str(l.kills),
                     str(l.deaths), l.kd, str(l.points), l.rank,
                     ("%s (%d)" % (_short(nem[0], 10), nem[1])) if nem else "-"])
    if not any(getattr(l, "nemesis", None) for l in lines):
        heads = heads[:-1]              # no nemesis anywhere (co-op): no column (build 218)
        rows = [r[:-1] for r in rows]
    order = sorted(l.slot for l in lines)
    by_slot = {l.slot: l for l in lines}
    kt = "KILL TABLE: ROW DESTROYED COLUMN  (DIAGONAL: CRASHES)"

    def layout(k):
        """(columns, table width, award lines per player, height) at scale k."""
        xs, tw = _columns(ctx, heads, rows, [10 * k] * len(heads), 9 * k, 0)
        room = w - 12 * k
        aw = []
        for l in lines:
            names = l.award_names()
            n = len(_wrap(names, max(8, room / (CHAR_W8 / 8.0 * 8 * k)))) if names else 0
            aw.append(n)
        h = (32 + ROW) * k + sum(ROW + n * AWARD_ROW for n in aw) * k + 4 * k
        h += (ROW - 2) * k * (2 + len(order))      # kill table: label, numbers, rows
        if foot:
            h += 12 * k
        return xs, tw, aw, h

    k = 1.0
    xs, tw, aw, h = layout(k)
    k = max(K_MIN, min(1.0, w / tw if tw > w else 1.0, (2 * hh - 6) / h))
    if k < 1.0:
        xs, tw, aw, h = layout(k)
    text = cockpit.text
    left = -hw + 10
    y = -hh + 14 * k
    text(ctx, title, 0, y, 15 * k, WIN_RGB)
    y += 18 * k
    for (name, align), x in zip(heads, xs):
        text(ctx, name, left + x, y, 9 * k, cockpit.GREY, align)
    y += ROW * k
    for i, l in enumerate(lines):
        rgb = rgb_of(l.slot)
        for (name, align), x, v in zip(heads, xs, rows[i]):
            c = rgb if name == "PLAYER" else (WIN_RGB if name == "RATING" and i == 0
                                               else cockpit.WHITE)
            text(ctx, v, left + x, y, 10 * k, c, align)
        y += AWARD_ROW * k
        names = l.award_names()
        for part in _wrap(names, max(8, (w - 12 * k) / (CHAR_W8 / 8.0 * 8 * k))):
            text(ctx, part, left + 12 * k, y, 8 * k, AWARD_RGB, -1)
            y += AWARD_ROW * k
        y += (ROW - AWARD_ROW) * k
    y += 4 * k
    # the kill table: who destroyed whom; the diagonal is crashes (destroyed by nobody)
    if _width(ctx, kt, 8 * k) > w:
        kt = "KILLS: ROW DESTROYED COLUMN"
    text(ctx, kt, left, y, 8 * k, cockpit.GREY, -1)
    y += (ROW - 2) * k
    namew = max(_width(ctx, "%d %s" % (number(s), _short(by_slot[s].name, 10)), 9 * k)
                for s in order)
    x0 = left + namew + GAP * k + 6 * k
    cw = min(24 * k, (hw - 10 - x0) / max(1, len(order)))
    for j, s in enumerate(order):
        text(ctx, str(number(s)), x0 + j * cw, y, 9 * k, rgb_of(s))
    y += (ROW - 2) * k
    for s in order:
        if y > hh - 4:
            break
        l = by_slot[s]
        text(ctx, "%d %s" % (number(s), _short(l.name, 10)), left, y, 9 * k, rgb_of(s), -1)
        for j, v in enumerate(order):
            n = l.crashes if v == s else l.victims[j]
            c = cockpit.GREY if n == 0 else (cockpit.RED if v == s else cockpit.WHITE)
            text(ctx, str(n), x0 + j * cw, y, 9 * k, c)
        y += (ROW - 2) * k
    if foot:
        text(ctx, foot, 0, hh - 8 * k, 9 * k, cockpit.GREY)
    return k


def draw_round(ctx, lines, title, hw, hh, rgb_of=None, number=None, game=None):
    """A round's end: each player's kills and deaths this round (Brian: "only kill / deaths
    shown at the end of rounds"), the most kills first; with game (slot -> tally.Line, the game
    so far) the game's kills and deaths beside them too, and each one's nemesis (build 217).
    Build 255: columns by the text's widths, shrunk to fit (names ran into the scores)."""
    text = cockpit.text
    rgb_of = rgb_of or (lambda s: cockpit.WHITE)
    number = number or (lambda s: s + 1)
    rows = sorted(lines, key=lambda l: (-l.kills, l.deaths, l.slot))
    nems = any((game[l.slot].nemesis if game and l.slot in game else
                (None if game else l.nemesis)) for l in rows)   # none (co-op): no column
    if game:                            # ROUND K D | GAME K D | NEMESIS
        heads = [("", -1), ("K", 0), ("D", 0), ("K", 0), ("D", 0), ("NEMESIS", -1)]
    else:
        heads = [("", -1), ("PIRATES" if rows and getattr(rows[0], "coop", False) else "KILLS", 0), ("DEATHS", 0), ("NEMESIS", -1)]
    vals = []
    for l in rows:
        g = game.get(l.slot) if game else None
        nem = (g.nemesis if g is not None else None) if game else l.nemesis
        v = ["%d %s" % (number(l.slot), _short(l.name, 12)), str(l.kills), str(l.deaths)]
        if game:
            v += [str(g.kills) if g else "-", str(g.deaths) if g else "-"]
        v.append("%s (%d)" % (_short(nem[0], 10), nem[1]) if nem else "-")
        vals.append(v)
    if not nems:
        heads = heads[:-1]
        vals = [v[:-1] for v in vals]
    sizes = [12] * (len(heads) - 1) + [10 if nems else 12]

    def cols(k):
        xs, tw = _columns(ctx, heads, vals, [z * k for z in sizes], 9 * k, 0)
        if game:                        # a wider gap between ROUND and GAME
            xs = xs[:3] + [x + 2 * GAP * k for x in xs[3:]]
            tw += 2 * GAP * k
        return xs, tw

    xs, tw = cols(1.0)
    width = 2 * hw - 24
    k = max(K_MIN, min(1.0, width / tw if tw else 1.0))
    if k < 1.0:
        xs, tw = cols(k)
    xn = -tw / 2.0                      # the table centred
    h = (58 + ROW * 1.5 * len(rows)) * k
    top = -h / 2.0
    pw = max(2 * hw, tw + 24)
    ctx.rgba(*PANEL).rectangle(-pw / 2.0, top, pw, h).fill()
    y = top + 14 * k
    text(ctx, title, 0, y, 15 * k, WIN_RGB)
    y += 20 * k
    if game:
        text(ctx, "ROUND", xn + (xs[1] + xs[2]) / 2, y, 9 * k, cockpit.GREY)
        text(ctx, "GAME", xn + (xs[3] + xs[4]) / 2, y, 9 * k, cockpit.GREY)
        y += ROW * k
    for (name, align), x in zip(heads, xs):
        if name:
            text(ctx, name, xn + x, y, 9 * k, cockpit.GREY, align)
    y += ROW * 1.3 * k
    for l, v in zip(rows, vals):
        for j, ((name, align), x, t) in enumerate(zip(heads, xs, v)):
            c = rgb_of(l.slot) if j == 0 else (cockpit.GREY if t == "-" else cockpit.WHITE)
            text(ctx, t, xn + x, y, sizes[j] * k, c, align)
        y += ROW * 1.5 * k
    return k


def title_for(spec, final):
    """The panel's title: the round's, or the game's at the end."""
    if final:
        return "GAME OVER: FINAL RESULTS"
    if spec.rounds == 1:                # a one-round game: no "round 1 of 1" (build 215)
        return "RESULTS"
    of = (" OF %d" % spec.rounds) if spec.rounds else ""
    return "ROUND %d%s RESULTS" % (spec.match + 1, of)
