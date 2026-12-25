"""A game controller (Raspberry Pi host, P2).

Any pad SDL knows as a game controller (Xbox, PlayStation, 8BitDo, ...): its
controls are named by position (Xbox names: A south, B east, X west, Y north),
so the tables here serve them all. Pads can be plugged in and out while the
game runs; unplugging lets go of whatever the pad held.

Two maps (Brian, 2026-11-19):
- Flying (looking at space): FLIGHT. Analogue sticks: left up / down the
  power (where the stick sits is the speed: top full, bottom stopped, centre
  half), left left / right yaw; right up / down pitch, left / right roll.
  Left trigger missile, left bumper E.C.M. (Hardcore; otherwise it is
  automatic), right trigger fire, right bumper energy bomb, D-pad the views,
  Start the pause menu, the Xbox button held 1 s the escape pod. A held: jump
  drive; B: docking computer on / off; X: hyperspace (held 1 s: galactic);
  Y: the in-flight screens in turn, then back to space; left stick click: arm
  the missile (Hardcore); right stick click: the next view.
- On the in-flight screens (charts, status, inventory, market, system data):
  SCREEN_MAP. The sticks still fly (the game runs on, as in Elite) and the
  right trigger fires; the D-pad moves the chart cursor or scrolls, A selects
  (the badge's C), X system data (D), B back to space (F), Y the next screen,
  Back the search on the Galactic chart (the badge's B), Start the pause menu.
- Everywhere else (title, docked, the pause menu, after the ship is lost):
  BADGE_MAP, the pad as the badge's buttons and joystick, so every screen works
  as on the badge: D-pad / left stick the joystick, A = C, X = D, B = F,
  Y = B, Start = A, bumpers E / B (previous / next tab), Back the Options (=).
On-screen hints name the pad's buttons once the pad was the last thing used
(labels(), drawn by ctx_pygame): "C: buy" reads "A: buy".

The 8BitDo Micro (no sticks; Brian, 2026-11-28) has its own maps, MICRO_*: its
D-pad arrives as the left stick (on or off) and is the badge's joystick
everywhere, flying included (pitch and roll); its X arrives as SDL's "y" and its Y
as "x", so the maps go by what is printed on it. Flying: A fire, B missile, Y the
docking computer, X held the jump drive, L / R slower / faster, L2 E.C.M., R2
the energy bomb, - the next view, + the pause menu, Home held 1 s the escape pod.
Its star button sends nothing.
"""
import pygame

import pad_core
from pad_core import *      # noqa: F401,F403  (the maps, for whoever asks here)

try:
    from pygame._sdl2 import controller as sdl_controller
except ImportError:         # an old pygame: no pads
    sdl_controller = None

_BUTTONS = {
    pygame.CONTROLLER_BUTTON_A: "a", pygame.CONTROLLER_BUTTON_B: "b",
    pygame.CONTROLLER_BUTTON_X: "x", pygame.CONTROLLER_BUTTON_Y: "y",
    pygame.CONTROLLER_BUTTON_BACK: "back", pygame.CONTROLLER_BUTTON_GUIDE: "guide",
    pygame.CONTROLLER_BUTTON_START: "start",
    pygame.CONTROLLER_BUTTON_LEFTSTICK: "leftstick",
    pygame.CONTROLLER_BUTTON_RIGHTSTICK: "rightstick",
    pygame.CONTROLLER_BUTTON_LEFTSHOULDER: "leftshoulder",
    pygame.CONTROLLER_BUTTON_RIGHTSHOULDER: "rightshoulder",
    pygame.CONTROLLER_BUTTON_DPAD_UP: "dpup", pygame.CONTROLLER_BUTTON_DPAD_DOWN: "dpdown",
    pygame.CONTROLLER_BUTTON_DPAD_LEFT: "dpleft", pygame.CONTROLLER_BUTTON_DPAD_RIGHT: "dpright",
}
_AXES = {
    pygame.CONTROLLER_AXIS_LEFTX: "leftx", pygame.CONTROLLER_AXIS_LEFTY: "lefty",
    pygame.CONTROLLER_AXIS_RIGHTX: "rightx", pygame.CONTROLLER_AXIS_RIGHTY: "righty",
    pygame.CONTROLLER_AXIS_TRIGGERLEFT: "lefttrigger",
    pygame.CONTROLLER_AXIS_TRIGGERRIGHT: "righttrigger",
}


class Pads(pad_core.Pads):
    """pygame's controllers and events, for pad_core.Pads."""

    def __init__(self, feed, app=None, log=False, kind="auto"):
        super().__init__(feed, app, log, kind)
        self.open = {}              # instance id -> Controller, kept open
        if sdl_controller is not None:
            sdl_controller.init()
            for i in range(pygame.joystick.get_count()):
                self._open(i)

    def _open(self, index):
        if sdl_controller is None or not sdl_controller.is_controller(index):
            return
        c = sdl_controller.Controller(index)
        jid = c.as_joystick().get_instance_id()
        if jid not in self.pads:
            self.open[jid] = c
            self.add(jid, c.name)

    def handle(self, event):
        """Pass a pygame event on. True if it was a pad's."""
        t = event.type
        if t == pygame.CONTROLLERDEVICEADDED:
            self._open(event.device_index)
        elif t == pygame.CONTROLLERDEVICEREMOVED:
            self.remove(event.instance_id)
            self.open.pop(event.instance_id, None)
        elif t in (pygame.CONTROLLERBUTTONDOWN, pygame.CONTROLLERBUTTONUP):
            name = _BUTTONS.get(event.button)
            if name is not None:
                self.button(event.instance_id, name, t == pygame.CONTROLLERBUTTONDOWN)
        elif t == pygame.CONTROLLERAXISMOTION:
            name = _AXES.get(event.axis)
            if name is not None:
                self.axis(event.instance_id, name, max(-1.0, event.value / 32767.0))
        else:
            return False
        return True
