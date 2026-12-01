"""The Pi's multiplayer links, switched on and off from the MULTIPLAYER lobby (Brian,
2026-12-01: "a multiplayer menu with options to switch badge connections on / off").

Links is the platform's `radio`: calling it opens a link for what is on now, as the
flags did before (run.radio_maker):
- BADGES: through a 2024 badge running ESP-NOW Link on USB (net_bridge, --bridge);
- NETWORK: other computers over UDP (net_udp, --duel);
- both: relayed into one game (net_relay).
The flags say what is on at the start; the lobby's lines change it for this run.

The game (ace.py) finds `rows()` and `toggle(i)` on the radio and draws a line for each
row; the badge's radio has neither, so nothing changes there.
"""

DUEL_PORT = 47001           # run.py's --duel default
BADGES, NETWORK = 0, 1
NAMES = ("BADGES", "NETWORK")


class Links:
    def __init__(self, bridge=None, duel=None):
        self.device = bridge or "auto"          # where the link badge is (found by itself)
        self.port = duel or DUEL_PORT
        self.on = [bool(bridge), bool(duel)]

    def any(self):
        return any(self.on)

    def rows(self):
        """The lobby's lines: (name, on) for each link."""
        return [(NAMES[i], self.on[i]) for i in range(len(NAMES))]

    def toggle(self, i):
        """Switch link i; False (nothing changed) if it is the last one on."""
        if self.on[i] and sum(self.on) == 1:
            return False
        self.on[i] = not self.on[i]
        return True

    def __call__(self):
        badges, network = self.on
        if badges and network:
            import net_bridge
            import net_relay
            import net_udp
            radio = net_bridge.Link(self.device)
            try:
                return net_relay.Link(radio, net_udp.Link(self.port))
            except Exception:
                radio.close()
                raise
        if badges:
            import net_bridge
            return net_bridge.Link(self.device)
        if network:
            import net_udp
            return net_udp.Link(self.port)
        raise OSError("no link on")
