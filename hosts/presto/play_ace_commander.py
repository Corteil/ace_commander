# ICON joystick
# NAME Ace Commander
# DESC Wireframe space trading and combat
import sys

sys.path.insert(0, "/ace_commander_app")    # the game and hosts/presto's files (build_presto.py)

import host_presto    # noqa: E402

host_presto.main()
