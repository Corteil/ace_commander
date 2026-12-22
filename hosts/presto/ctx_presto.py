"""The game's ctx drawing calls on the Presto's PicoGraphics, one canvas unit a pixel on
its 240 x 240 screen. The state, paths and hint names are the Tufty's (ctx_tufty.Ctx);
only what reaches the screen differs.

PicoGraphics takes whole numbers and has no see-through colours: a dark band behind
text is drawn solid black, and a fading flash as a darker colour.
"""
from ctx_tufty import Ctx as _Ctx, relabel
from fonts_presto import FONTS

# (largest game text size, font, times its size): about the badge's own text widths
SIZES = ((10, 9, 1), (12, 10, 1), (14, 12, 1), (16, 13, 1), (19, 15, 1), (24, 10, 2), (30, 13, 2))
WRAP = 10000            # never: text() wraps at this many pixels


class Ctx(_Ctx):
    def __init__(self, display, ox=120, oy=120):
        _Ctx.__init__(self, display, None, None, None, ox, oy)

    def _pen(self):
        if self._pen_dirty:
            r, g, b, a = self._rgba
            if a < 255:
                r = r * a // 255
                g = g * a // 255
                b = b * a // 255
            s = self.screen
            s.set_pen(s.create_pen(r, g, b))
            self._pen_dirty = False

    def fill(self):
        sh = self._shape
        ox = self.ox
        oy = self.oy
        if sh is not None and sh[0] == "rect":
            self._fill_rect(sh[1], sh[2], sh[3], sh[4])
        elif sh is not None:
            self._pen()
            self.screen.circle(int(ox + sh[1] + 0.5), int(oy + sh[2] + 0.5), int(sh[3] + 0.5))
        else:
            for sub in self._path:
                if len(sub) >= 6:       # at least a triangle
                    self._pen()
                    self.screen.polygon([(int(ox + sub[i] + 0.5), int(oy + sub[i + 1] + 0.5))
                                         for i in range(0, len(sub), 2)])
        self._shape = None
        self._path = []
        return self

    def _seg(self, x0, y0, x1, y1):
        ox = self.ox + 0.5
        oy = self.oy + 0.5
        self._pen()
        if self.line_width < 2:
            self.screen.line(int(ox + x0), int(oy + y0), int(ox + x1), int(oy + y1))
        else:
            self.screen.line(int(ox + x0), int(oy + y0), int(ox + x1), int(oy + y1),
                             int(self.line_width + 0.5))

    def _pick(self, size):
        """The font for a game text size, chosen on the display. Returns its scale."""
        for top, px, k in SIZES:
            if size <= top:
                break
        else:
            px = 15
            k = int(size * 0.88 / px + 0.5)
        if px != self._font:
            self.screen.set_font(FONTS[px])
            self._font = px
        return k

    def measure(self, s, size):
        k = self._pick(size)
        if self.labels:
            s = relabel(s, self.labels)
        return self.screen.measure_text(s, k, 0), FONTS[self._font][0] * k

    def text(self, s):
        s = str(s)
        if self.labels:
            s = relabel(s, self.labels)
        k = self._pick(self.font_size)
        scr = self.screen
        x = self.ox + self._cx
        if self.text_align != "left":
            w = scr.measure_text(s, k, 0)
            x -= w / 2 if self.text_align == "center" else w
        y = self.oy + self._cy
        h = FONTS[self._font][0] * k
        if self.text_baseline == "middle":
            y -= h / 2
        elif self.text_baseline in ("bottom", "alphabetic"):
            y -= h
        self._pen()
        scr.text(s, int(x + 0.5), int(y + 0.5), WRAP, k, 0, 0)
        self._path = []
        return self
