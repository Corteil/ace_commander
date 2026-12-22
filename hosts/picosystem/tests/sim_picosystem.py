"""A PC stand-in for the PicoSystem's MicroPython builtins the game uses (firmware v2.0.0),
drawn with Pillow at 120 x 120 so frames can be looked at. As strict as the C: whole numbers
only, pens 0 to 15, text as wide as on the device (the letters' shapes here are Pillow's).
No firmware code copied."""
import builtins

from PIL import Image, ImageDraw, ImageFont

UP, DOWN, LEFT, RIGHT, A, B, X, Y = 23, 20, 22, 21, 18, 19, 17, 16
# how wide each character of its font is, from space on
WIDTHS = [int(c) for c in "225767623366252455555555552245466666655666665766666666676664446835545555523527555554"
          "355765542460"]


def ints(*v):
    for n in v:
        if type(n) is not int:
            raise TypeError("can't convert %r to int" % (n,))
        assert -(1 << 31) <= n < 1 << 31, n


class Pico:
    def __init__(self):
        self.img = Image.new("RGB", (120, 120))
        self.d = ImageDraw.Draw(self.img)
        self.font = ImageFont.load_default(8)
        self.held = set()
        self.before = set()
        self.cur = (0, 0, 0)
        self.box = (0, 0, 120, 120)
        self.texts = []         # what was written since the last clear
        self.charge = 80        # what battery() says
        self.led_now = (0, 0, 0)
        self.played = []
        self.longest = 0        # the longest line drawn, in pixels
        self.calls = 0
        self.flips = 0
        self.started = 0

    def frame(self, *keys):
        """The buttons as start() reads them, once a frame."""
        self.before = self.held
        self.held = set(keys)

    # ---- the builtins
    def pen(self, r, g, b):
        ints(r, g, b)
        assert 0 <= min(r, g, b) and max(r, g, b) <= 15, (r, g, b)
        self.cur = (r * 17, g * 17, b * 17)

    def clip(self, x=0, y=0, w=120, h=120):
        ints(x, y, w, h)
        self.box = (x, y, x + w, y + h)

    def _paint(self, draw):
        """draw(d) within the clip."""
        self.calls += 1
        if self.box == (0, 0, 120, 120):
            draw(self.d)
            return
        keep = self.img.copy()
        draw(self.d)
        part = self.img.crop(self.box)
        self.img.paste(keep)
        self.img.paste(part, self.box[:2])

    def clear(self):
        self.texts = []
        self.d.rectangle((0, 0, 120, 120), fill=self.cur)

    def pixel(self, x, y):
        ints(x, y)
        self._paint(lambda d: d.point((x, y), fill=self.cur))

    def frect(self, x, y, w, h):
        ints(x, y, w, h)
        assert w >= 0 and h >= 0
        if w and h:
            self._paint(lambda d: d.rectangle((x, y, x + w - 1, y + h - 1), fill=self.cur))

    def rect(self, x, y, w, h):
        ints(x, y, w, h)
        self._paint(lambda d: d.rectangle((x, y, x + w - 1, y + h - 1), outline=self.cur))

    def hline(self, x, y, n):
        self.frect(x, y, n, 1)

    def vline(self, x, y, n):
        self.frect(x, y, 1, n)

    def line(self, x0, y0, x1, y1):
        ints(x0, y0, x1, y1)
        self.longest = max(self.longest, abs(x1 - x0), abs(y1 - y0))
        self._paint(lambda d: d.line((x0, y0, x1, y1), fill=self.cur))

    def measure(self, s):
        assert type(s) is str
        return sum(WIDTHS[ord(c) - 32] + 1 for c in s), 8

    def text(self, s, x, y):
        ints(x, y)
        w = self.measure(s)[0]
        self.texts.append((s, x, y, w))
        for c in s:
            self._paint(lambda d: d.text((x, y - 1), c, fill=self.cur, font=self.font))
            x += WIDTHS[ord(c) - 32] + 1

    def button(self, k):
        return k in self.held

    def pressed(self, k):
        return k in self.held and k not in self.before

    def led(self, r, g, b):
        ints(r, g, b)
        assert 0 <= min(r, g, b) and max(r, g, b) <= 100
        self.led_now = (r, g, b)

    def flip(self):
        self.flips += 1

    def start(self):
        self.started += 1

    def battery(self):
        return self.charge

    def voice(self, *a):
        ints(*a)
        assert len(a) == 9
        pico = self

        class V:
            def play(self, hz, ms, volume=100):
                ints(hz, ms, volume)
                assert 0 <= volume <= 100
                bend, every = a[4], a[5]
                end = hz + (bend * ((ms + a[3]) // every) if every else 0)
                assert min(hz, end) >= 50, (hz, end)    # the note's bend is not stopped at 0
                pico.played.append((hz, ms, volume))
        return V()

    def install(self):
        for n in ("pen", "clip", "clear", "pixel", "frect", "rect", "hline", "vline", "line",
                  "measure", "text", "button", "pressed", "led", "flip", "start", "battery"):
            setattr(builtins, n, getattr(self, n))
        builtins.Voice = self.voice
        for n in ("UP", "DOWN", "LEFT", "RIGHT", "A", "B", "X", "Y"):
            setattr(builtins, n, globals()[n])

    def save(self, path, scale=4):
        self.img.resize((120 * scale, 120 * scale), Image.NEAREST).save(path)
