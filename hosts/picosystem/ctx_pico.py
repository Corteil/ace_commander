"""The flight view's ctx drawing calls (cockpit.py) on the PicoSystem's 120 x 120 screen, at
half the badge's scale: canvas (0, 0) is the view's middle (cy: the pixel line it is on),
two canvas units a pixel.

Made for speed and no garbage: a line is drawn as line_to is called, not kept in a path,
since nothing left in the trimmed cockpit fills an outline. pen, line and frect are the
PicoSystem's own (its boot.py makes them builtins); they take whole numbers only.
"""
VIEW_W, VIEW_H = 120, 92        # the 3D view's pixels: the dashboard (dash_pico) is under it
CX = VIEW_W // 2


class Ctx:
    line_width = 1.5            # (set by cockpit; every line is one pixel here)

    def __init__(self):
        self.x = self.y = 0
        self.cy = VIEW_H // 2

    def rgb(self, r, g, b):
        pen(int(r * 15), int(g * 15), int(b * 15))
        return self

    def begin_path(self):
        return self

    def move_to(self, x, y):
        self.x = CX + (int(x) >> 1)
        self.y = self.cy + (int(y) >> 1)
        return self

    def line_to(self, x, y):
        x = CX + (int(x) >> 1)
        y = self.cy + (int(y) >> 1)
        line(self.x, self.y, x, y)
        self.x = x
        self.y = y
        return self

    def stroke(self):
        return self

    def rectangle(self, x, y, w, h):
        w = int(w) >> 1
        h = int(h) >> 1
        frect(CX + (int(x) >> 1), self.cy + (int(y) >> 1), w if w > 0 else 1, h if h > 0 else 1)
        return self

    def fill(self):
        return self
