"""The Presto's side of the platform layer, as platform_tildagon is the badge's.
host_presto sets config.platform to this module before the game is imported.

The badge's ring of 12 LEDs is shown on the Presto's 7 back LEDs, each lit as the
brightest of the ring's LEDs nearest it. Its piezo buzzer plays the game's sounds
(sound_presto). No tilt sensor; text entry is the game's letter picker on the pad.
"""

# each back LED (0 bottom right, then anticlockwise seen from the front to 6, bottom
# left: Pimoroni's presto.cpp) and the ring's LEDs (1-12, ace.LED_ANGLE1) nearest it
BACK = ((5, 6), (3, 4), (2,), (1, 12), (11,), (9, 10), (7, 8))


def owner_name():
    """No badge settings here: the game uses its own default name."""
    return None


class App:
    """The game's base class: nothing to do (the badge's is the firmware's app.App)."""

    def __init__(self):
        pass


class Platform:
    def __init__(self, app):
        self.app = app
        self.leds = True
        self.leds_on = False    # the game has the LEDs lit or dark for its own effects
        self.tilt_ok = False
        self.tx = self.ty = 0.0
        self.fast = False       # host_presto runs the frames
        self.quit = False       # the game asked to leave
        self.dialog = None      # the text entry open (text_dialog), if any
        self.gamepad = None     # (no GAMEPAD line in Options: the pad is the only control)
        self.presto = None      # set by host_presto,
        self.buzzer = None      # with these
        self.sound_ok = False
        self.ck = None
        self.shown = [(0, 0, 0)] * 7

    # ---- sound
    def sound(self, name):
        self.buzzer.play(name)

    def sound_step(self):
        self.buzzer.step()

    def set_volume(self, v):
        if self.buzzer is not None:
            self.buzzer.set_volume(v)

    def sound_stop(self):
        if self.buzzer is not None:
            self.buzzer.stop()

    # ---- the LEDs
    def _show(self, i, rgb):
        if rgb != self.shown[i] and self.presto is not None:
            self.shown[i] = rgb
            self.presto.set_led_rgb(i, rgb[0], rgb[1], rgb[2])

    def leds_rgb(self, r, g, b):
        self.leds_on = True
        rgb = (r, g, b)
        for i in range(7):
            self._show(i, rgb)

    def leds_each(self, values, rgb):
        self.leds_on = True
        r, g, b = rgb
        for i in range(7):
            v = 0
            for n in BACK[i]:
                v = max(v, int(values[n]))
            self._show(i, (r * v // 255, g * v // 255, b * v // 255))

    def leds_release(self):
        if self.leds_on:
            self.leds_rgb(0, 0, 0)
            self.leds_on = False

    # ---- the rest
    def set_gamepad(self, on):
        pass

    def tilt(self):
        return False

    def keyboard_fitted(self):
        return False

    def text_dialog(self, title):
        """The game's letter picker (picker.py), which host_presto gives the pad's buttons."""
        from ace_commander.picker import LetterPicker
        self.dialog = LetterPicker(title, self.ck)
        return self.dialog

    async def run(self, render_update):
        raise RuntimeError("on the Presto, host_presto runs the frames")

    def minimise(self):
        self.quit = True
