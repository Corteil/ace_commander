"""The monitor's hints, named for what you hold: a gamepad's buttons, or the badge's own. The game
writes them with the badge's letters ("C: buy   D: sell"), as on the Pi (hosts/pi/ctx_pygame.py)."""

TITLE = "< > choose   C: select"        # the title screen's hint (title.py)
_JOINS = (", ", " or ", " / ", "/")
_done = {}


def _letter(s, i):
    return i < len(s) and s[i] in "ABCDEF"


def relabel(s, labels):
    """s with the button letters before a colon ("C: buy", "C, D or F: back") named as in labels."""
    out, frm, i = "", 0, 0
    while i < len(s):
        if _letter(s, i) and (i == 0 or not (s[i - 1].isalpha() or s[i - 1].isdigit())):
            j = i + 1
            more = True
            while more:
                more = False
                for join in _JOINS:
                    if s.startswith(join, j) and _letter(s, j + len(join)):
                        j += len(join) + 1
                        more = True
                        break
            if s[j:j + 1] == ":":
                out += s[frm:i]
                for k in range(i, j):       # (the joins have no capitals)
                    out += labels.get(s[k], s[k])
                frm = i = j
                continue
        i += 1
    return out + s[frm:]


def wrap(ctx, labels):
    """Have ctx's text() rename the hints. labels(): the names now, or None for the badge's own."""
    text = ctx.text

    def renamed(s):
        s = str(s)
        if ":" in s:
            names = labels()
            if names is not None:
                key = (s, id(names))
                got = _done.get(key)
                if got is None:
                    if len(_done) > 60:
                        _done.clear()
                    got = _done[key] = relabel(s, names)
                s = got
            elif s == TITLE:
                s += "   F: quit"           # (only without a gamepad: app.py's frame)
        return text(s)
    ctx.text = renamed


def notice(ctx, words):
    """A line in the monitor's top left corner, clear of the titles."""
    ctx.no_clip()
    ctx.rgb(0, 0, 0).rectangle(-158, -118, 104, 16).fill()
    ctx.font_size, ctx.text_align, ctx.text_baseline = 12, ctx.LEFT, ctx.MIDDLE
    ctx.rgb(1, 0.25, 0.2).move_to(-154, -110).text(words)
