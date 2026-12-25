"""The badge's platform (platform_tildagon.py) with the monitor for a screen. make() gives what
config.platform wants: App, Input, owner_name and a Platform whose frame loop draws on the
monitor, and only now and then on the badge."""
import time

LCD_EVERY = 3000        # ms between pictures on the badge's own screen: each costs about 25 ms


def make(pt, cockpit_app):
    # The game's sound may be set to the monitor's port: it is left alone, as with the mirror.
    mirror_on = pt.mirror_on
    pt.mirror_on = lambda port: port == cockpit_app.port or mirror_on(port)

    class Platform(pt.Platform):
        async def run(self, render_update):
            await cockpit_app.frames(self.app, render_update)

        def minimise(self):
            cockpit_app.leaving = True
            pt.Platform.minimise(self)

    def controls_in(owner, controls):
        """The badge's buttons and keyboard, and the gamepad."""
        cockpit_app.pads.feed.attach(controls)
        return pt.Input(owner, controls)

    class Module:
        App = pt.App
        Input = staticmethod(controls_in)
        owner_name = staticmethod(pt.owner_name)
    Module.Platform = Platform
    return Module


class Rate:
    """Frame times, printed every so often: PERF-like, for the console."""

    def __init__(self, every=100):
        self.every = every
        self.clear()

    def clear(self):
        self.n = self.worst = self.up = self.draw = self.send = 0
        self.t0 = time.ticks_ms()

    def add(self, a, b, c, d):
        diff = time.ticks_diff
        self.up += diff(b, a)
        self.draw += diff(c, b)
        self.send += diff(d, c)
        self.worst = max(self.worst, diff(d, a))
        self.n += 1
        if self.n >= self.every:
            ms = diff(time.ticks_ms(), self.t0)
            n = self.n
            print("HDMI %.1f fps, frame %.1f ms: update %.1f draw %.1f send %.1f worst %.1f" % (
                1000 * n / ms, ms / n, self.up / n / 1000, self.draw / n / 1000, self.send / n / 1000,
                self.worst / 1000))
            self.clear()
