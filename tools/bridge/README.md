# The ESP-NOW USB dongle has moved

The dongle that was here (builds 168-194: `main.py`, `atoms3_led.py` for the M5Stack AtomS3
Lite, `tidal_screen.py` for the 2022 EMF badge) is now its own project, with the library it
shares with ESP-NOW Link and this game's Pi host:

**https://github.com/Corteil/espnow-bridge**: `dongle/` and `tools/install_dongle.py`.

    python3 tools/install_dongle.py PORT atoms3      (from an espnow-bridge checkout)

`run.py --bridge` finds the dongle as before (`hosts/pi/net_bridge.py`, on that library's
`host.Link` since build 196). It was first run on an AtomS3 Lite on 2026-12-02 (BUILD_NOTES,
under builds 193 / 194).
