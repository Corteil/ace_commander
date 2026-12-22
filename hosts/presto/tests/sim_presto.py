"""A PC stand-in for the Presto's firmware calls the host makes (presto.Presto and
PicoGraphics, firmware v2.0.0), drawn with Pillow so frames can be looked at. As strict
as the C: whole numbers only, fonts read from the same bytes. No firmware code copied."""
from PIL import Image, ImageDraw


def _ints(*v):
    for n in v:
        if type(n) is not int:
            raise TypeError("can't convert %r to int" % (n,))
        assert -(1 << 31) <= n < 1 << 31, n


class Graphics:
    def __init__(self, w=240, h=240):
        self.size = (w, h)
        self.img = Image.new("RGB", self.size)
        self.d = ImageDraw.Draw(self.img)
        self.pen = (0, 0, 0)
        self.font = None
        self.texts = []         # what was written since the last clear

    def get_bounds(self):
        return self.size

    def create_pen(self, r, g, b):
        _ints(r, g, b)
        assert 0 <= min(r, g, b) and max(r, g, b) <= 255, (r, g, b)
        return (r >> 3) << 11 | (g >> 2) << 5 | b >> 3

    def set_pen(self, p):
        _ints(p)
        self.pen = ((p >> 11) << 3, (p >> 5 & 63) << 2, (p & 31) << 3)

    def clear(self):
        self.texts = []
        self.d.rectangle((0, 0) + self.size, fill=self.pen)

    def rectangle(self, x, y, w, h):
        _ints(x, y, w, h)
        if w > 0 and h > 0:
            self.d.rectangle((x, y, x + w - 1, y + h - 1), fill=self.pen)

    def line(self, x0, y0, x1, y1, thickness=1):
        _ints(x0, y0, x1, y1, thickness)
        assert abs(y1 - y0) < 32768 and abs(x1 - x0) < 32768, "wraps round in the C"
        self.d.line((x0, y0, x1, y1), fill=self.pen, width=thickness)

    def circle(self, x, y, r):
        _ints(x, y, r)
        assert r >= 0
        self.d.ellipse((x - r, y - r, x + r, y + r), fill=self.pen)

    def polygon(self, pts):
        if type(pts) is not list or not pts:
            raise TypeError("poly(): can't convert object to list")
        for p in pts:
            if type(p) is not tuple or len(p) != 2:
                raise ValueError("poly(): can't convert object to tuple")
            _ints(*p)
        self.d.polygon(pts, fill=self.pen)

    def set_font(self, font):
        assert isinstance(font, (bytes, str))
        if isinstance(font, str) and font not in ("bitmap6", "bitmap8", "bitmap14_outline"):
            raise ValueError("unknown font")
        self.font = font

    def _widths(self, s):
        for ch in s:
            i = ord(ch) - 32
            if 0 <= i < 96:
                yield i, self.font[2 + i]

    def measure_text(self, s, scale=2, spacing=1):
        w = sum(n + spacing for i, n in self._widths(s)) * int(scale)
        return max(0, w - spacing * int(scale))

    def text(self, s, x, y, wordwrap=1 << 30, scale=2, angle=0, spacing=1):
        _ints(x, y, wordwrap, angle, spacing)
        self.texts.append(s)
        k = int(scale)
        f = self.font
        widest = f[1]
        for i, n in self._widths(s):
            for c in range(n):
                p = 107 + (i * widest + c) * 2
                v = f[p] << 8 | f[p + 1]
                for r in range(16):
                    if v >> r & 1:
                        self.rectangle(x + c * k, y + r * k, k, k)
            x += (n + spacing) * k


class Presto:
    def __init__(self):
        self.display = Graphics()
        self.leds = [(0, 0, 0)] * 7
        self.updates = 0

    def set_led_rgb(self, i, r, g, b):
        _ints(i, r, g, b)
        assert 0 <= i < 7 and 0 <= min(r, g, b) and max(r, g, b) <= 255
        self.leds[i] = (r, g, b)

    def update(self):
        self.updates += 1


class Buzzer:
    """presto.Buzzer: the tones it was given."""

    def __init__(self):
        self.tones = []

    def set_tone(self, freq, duty=0.5):
        assert freq == 0 or type(freq) is int and 50 <= freq < 20000, freq    # (PWM.freq takes an int)
        assert 0 <= duty <= 0.5
        self.tones.append((freq, duty))
        return freq >= 50
