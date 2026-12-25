"""Multiplayer (plans/MULTIPLAYER.md): up to eight players (four until build 238) in combat practice's
arena, each seeing the others' ships with their names. Rules only: the radio is
a link the platform gives (platform.radio(), e.g. net_espnow.Link on the badge):

    link.id          this device's id (bytes), the same on every packet it sends
    link.send(msg)   send bytes to everyone listening
    link.recv()      (sender id, bytes) for the next packet heard, or (None, None)

The lobby: everyone on the MULTIPLAYER page says HELLO a few times a second with
their commander's name, ship colour (cockpit.SHIP_COLOURS) and what they are
doing: in the LOBBY, HOSTing a game, JOINing one, or FLYING. One player hosts and
picks the mode; up to three others join (MAX_PLAYERS in all); the host sees who
joined and starts: START (the mode and the guests, in order) goes to the guests
a few times, in case one is lost, and everyone flies at once. The host is slot 0,
the guests slots 1-3 in the order they joined; in team modes the even slots are
RED (team 0) and the odd ones BLUE (team 1).

Modes (MODE_NAMES; Brian, 2026-11-25):
  DUEL           two players: a match is won by the last one with lives left (LIVES 1
                 by default: one kill), or FFA_WIN kills, or the most kills at TIME.
  FREE FOR ALL   everyone against everyone, KILLS TO WIN (the host's, FFA_WIN by default) wins.
  TEAMS          red against blue, TEAM_WIN kills wins; friendly fire only if the host
                 turns it on (FRIENDLY FIRE, build 219: in every mode with team-mates).
  CAPTURE FLAG   each team has a ring, RINGS (NEAR, NORMAL or FAR:
                 RING_DISTANCES) either side of the middle. Fly
                 through the other team's ring to take its flag (the ring goes
                 grey), then back through your own to score; CTF_WIN wins. A
                 carrier destroyed drops the flag: it goes home.
  CONVOY CO-OP   everyone defends a big freighter (convoy_ship.py) on its way
                 to a station from waves of pirates the host's game flies.
  CONVOY RAID    red defends the convoy, blue are raiders (with a few pirates).
  STATION CO-OP  everyone defends a space station (the host picks which, how long and
                 whether the waves grow) from pirates: some attack it, some try to dock.
                 Lost if it is destroyed or more than DOCK_LIMIT pirates dock.
  STATION RAID   red defends the station, blue raids it: its shield down, a raider flying
                 slowly into the slot docks, one of the DOCK_LIMIT (build 282).
A ship destroyed comes back after RESPAWN seconds at its team's start (behind its
home ring in Capture Flag), unless out of LIVES; a match won shows who won for
RESULT_FOR seconds, then the next starts.

The host's settings for every mode (Brian, 2026-12-01): TIME (a match ends then: most
kills or flags wins, or a DRAW; the convoy's trip and the station's hold are their
TIME), LIVES (out of lives, out of that match: the last player or team left wins; all
the defenders out, the convoy or station is lost) and ROUNDS (1, 3, 5 or UNLIMITED
matches; after the last, the final score, then everyone back to the lobby).

Who decides: your own game decides what hits you (lasers: the shooter says HIT;
missiles: the target's game flies them); the host decides the score, the flags,
the convoy and the pirates, and says so in STATE a few times a second (and at
once on a change). Pirates are ordinary ships in the host's game, which sends
their poses (NPCS); the others draw them as kind "npc" and send the host their
hits. In flight each player sends its pose (netplay.py) SEND_HZ times a second.

Leaving (Brian, 2026-11-25): the host leaving ends the game for everyone; a
guest leaving drops out of it, and the game ends when nobody else is left (but
CONVOY CO-OP carries on alone).
"""
import math
import random
import struct

from . import config, field, game, netplay, ships

MAX_PLAYERS = getattr(config, "max_players", 8) or 8  # players in a game (config.max_players:
                            # 8 since build 238; a test host may set another, build 186)
MAX_SLOTS = MAX_PLAYERS + 1     # slots: 0 the host (a server, with no ship: build 184's second
                                # pass, Brian: "Players should start at 1, server at zero, so
                                # number of players could be increased"), then the players.
                                # Every packet's per-slot fields are this long.

# ---- packets (all start with netplay.MAGIC and a kind byte) --------------------------
HELLO = 2
START_PKT = 3
END_PKT = 4                 # leaving the game (sent END_TIMES times: one may be lost)
END_TIMES = 3
HIT_PKT = 5                 # a laser hit: target slot, who (a slot, or NPC_SRC), damage x16
HIT_FMT = "<2sBBBH"
MISSILE_PKT = 6             # a missile: number, target (a slot, or NPC_BIT | npc id), where, way
MISSILE_FMT = "<2sBBBiiihhh"
GONE_PKT = 7                # a missile is gone: number, why, whose
GONE_FMT = "<2sBBBB"
GONE_HIT, GONE_ECM = 1, 2
GONE_ROCK = 3               # into a rock of Capture Flag's field (build 224)
AGAIN = 3                   # combat packets that matter go this many times
NEXT_PKT = 8                # a duel's next round (its number)
NEXT_FMT = "<2sBBH"
NPC_HIT_PKT = 9             # a hit on one of the host's ships: npc id, damage x16
NPC_HIT_FMT = "<2sBBH"
KILLED_PKT = 10             # we were destroyed: by whom (a slot, NPC_SRC or NOBODY), our death number
KILLED_FMT = "<2sBBH"
CLAIM_PKT = 11              # through a ring (Capture Flag): TAKE or CAPTURE, the ring's team, a number;
                            # or DOCK (Station Raid, build 282): a raider docked, 0, a number
CLAIM_FMT = "<2sBBBH"
TAKE, CAPTURE, DOCK = 1, 2, 3
STATE_PKT = 12              # the host's: match, result, time x10, scores, team scores, flags, convoy,
STATE_FMT = "<2sBBBH" + "h" * MAX_SLOTS + "hhBBBBB" + "B" * MAX_SLOTS + "B"
# (match, result, time, a score per slot, team scores, flags, convoy, docked, shield, matches
# won per slot (by team in [0], [1]), FINAL: the last match, then the lobby)
RESULTS_PKT = 14            # a server's results for one player, at the game's end (build 221):
RESULTS_FMT = "<2sBBBBBhI"  # slot, kills, deaths, Elite rating 0-9, score, awards (awards.py mask)
NPCS_PKT = 13               # the host's ships: count, then NPC_FMT each
NPCS_HEAD = "<2sBB"
NPC_FMT = "<BBBBhhhhhhhhh"  # id, type (game.PIRATES), flags, speed, x y z / 8, nose, roof x 16384
NPC_SIZE = struct.calcsize(NPC_FMT)
NPCS_HEAD_SIZE = struct.calcsize(NPCS_HEAD)
NPC_BIT = 0x80              # a missile's target: one of the host's ships
NPC_SRC = 254               # a hit or a kill by the host's pirates
NOBODY = 255                # killed by nobody (the sun, a crash...); no flag carrier
DQ_SRC = 253                # KILLED's by: left the playing field (DENSE's sphere, build 231)
EDGE_WARN = 1500            # Capture Flag: "FIELD EDGE" within this of the sphere (field.sphere_r)
EDGE_TIME = 10.0            # and outside it, this long to come back, or out of the match

BEAM_CONE = 0.98            # their laser drawn at you when their nose is this close to you
# MAGIC, kind, role, colour, mode, target id (the host's, for JOIN and FLYING),
# name (16 bytes, ASCII, padded with spaces), guests (the host's: 4 ids, NO_ID if none; a
# server's game has four, build 184),
# the team we'd like (NO_TEAM: any), options (the host's: OPT_PIRATES), each slot's team
# (the host's: 4 bytes, slot 0 first)
FMT = "<2sBBBB6s16s%dsBB%dsBBBBBBHBBBBB" % (6 * MAX_PLAYERS, MAX_SLOTS)   # ... the host's LIVES (0: unlimited), the defenders' colour,
# its team set-up (SIDES_CHOICES number, bit 4: RANDOM), the host's ROUNDS (0: unlimited), and
# the sender's laser colour (cockpit.laser_rgb; LASER_STANDARD: enemy orange) (build 182),
# and the host's convoy options (build 223): bits 0-1 the convoy's energy (CONVOY_ENERGIES),
# bits 2-3 PIRATES MAX (PIRATES_MAXES); and the host's Capture Flag field (field.py: its seed,
# build 224); and (build 227) the sender's device (bits 0-2, DEV_*) and the host's FIELD
# (bits 3-4, FIELD_NAMES); and (build 240) the sender's ship (NET_SHIPS) and the host's laser
# (LASER_KINDS, bits 0-1; bits 2-3 FITTED, ships.FIT_NAMES: build 243); and (build 243) the
# host's SHIP for everyone (0: the players choose, else NET_SHIPS[n - 1]); and (build 245)
# its SHIP for the second side in a teamed mode (blue, the raiders; the first byte is red's,
# the defenders'). PROTOCOL.md has every byte.
NO_TEAM = 255
# The ships a player may fly (ships.PLAY_SHIPS, build 240): HELLO sends the index.
NET_SHIPS = ships.PLAY_SHIPS
# The host's LASER (build 240): everyone's front laser in its game (game.LASERS). Keep the order.
LASER_KINDS = ("pulse", "beam", "military", "mining")      # (mining: Brian, build 240)
LASER_KIND_NAMES = ("PULSE", "BEAM", "MILITARY", "MINING")
# The sender's device (build 227, config.device_type, set by each host): who can draw a DENSE field
DEV_BADGE = 0               # the Tildagon badge (ESP32-S3)
DEV_RP2350 = 1              # the Tufty 2350 (and other RP2350 boards)
DEV_PC = 2                  # a Raspberry Pi 4 (a Pi 5 or a computer: DEV_FAST since build 237)
DEV_ZERO = 3                # a Pi Zero 2 class (the CardputerZero's CM0, a Pi 3): DENSE since build 236
DEV_FAST = 4                # a Raspberry Pi 5 or a computer (build 237: can draw HUGE)
DEV_NAMES = ("BADGE", "TUFTY", "PI", "PI ZERO", "PI 5")
DEV_TAGS = ("B", "T", "P4", "CZ", "P5")     # each device's tag in the lobbies (build 238)
DEV_MASK = 7
FIELD_SHIFT = 3
FIELD_NAMES = ("NORMAL", "DENSE", "NONE", "HUGE")  # Capture Flag's field (field.make's kind);
                            # NONE: no rocks (build 235); HUGE: 4 x DENSE (build 237)
FIELD_NONE = 2
FIELD_HUGE = 3
RINGS_SHIFT = 5             # the host's RINGS (build 261): bits 5-6 of the same byte
RING_DISTANCES = (5000.0, 3000.0, 7500.0)  # Capture Flag's RINGS: how far each ring is from the
RING_NAMES = ("NORMAL", "NEAR", "FAR")     # middle (NORMAL first: 0, what older devices do)
RING_ORDER = (1, 0, 2)      # the RINGS line's order: NEAR, NORMAL, FAR
RING_CUSTOM = 3             # RINGS bits 5-6 = 3: a server's own distance (build 262), RING_MIN +
RING_MIN = 2500             # RING_STEP x a step number 0-15: its low 3 bits in the convoy options
RING_MAX = 10000            # byte's bits 5-7 (COPT_RING_SHIFT), its high bit as this byte's bit 7
RING_STEP = 500             # (DEV_RING_HI). Older devices read 3 as NORMAL.
COPT_RING_SHIFT = 5
COPT_KILLS_SHIFT = 5        # and in FREE FOR ALL: KILLS TO WIN (KILLS_CHOICES, build 279)
DEV_RING_HI = 128


def kills_from(copt):
    """Free for all's KILLS TO WIN from the convoy options byte heard."""
    return KILLS_CHOICES[(copt >> COPT_KILLS_SHIFT) & 7]


def ring_code(z):
    """A ring distance as it goes on the air: (RINGS code 0-3, step number 0-15)."""
    z = int(z)
    for i, d in enumerate(RING_DISTANCES):
        if int(d) == z:
            return i, 0
    return RING_CUSTOM, max(0, min(15, (z - RING_MIN) // RING_STEP))


def ring_from(code, n):
    """The ring distance from what was heard (ring_code's inverse)."""
    if code == RING_CUSTOM:
        return RING_MIN + RING_STEP * (n & 15)
    return int(RING_DISTANCES[code]) if code < len(RING_DISTANCES) else int(RING_Z)
FIELD_ORDER = (0, 1, 3, 2)  # the FIELD line's order: NORMAL, DENSE, HUGE, NONE
HUGE_DEVICES = (DEV_FAST,)  # every player (and a server: it draws them all) on one of these, or
                            # no HUGE (build 237, Brian: "max size for pi5", 432 rocks)
DENSE_DEVICES = (DEV_PC, DEV_ZERO, DEV_FAST)   # every player on one of these, or the host can't pick DENSE
                            # (build 236: the CardputerZero too, Brian; ~39 fps, dips to 21)
ROCK_DEVICES = (DEV_PC, DEV_ZERO, DEV_FAST)   # every player on one of these, or no rocks at all (build 235,
                            # Brian: no asteroids on the badge or the Tufty, too slow to draw)
OPT_PIRATES = 1             # CONVOY RAID: pirates on the raiders' side (the host's choice)
# the pirates' skill (the host's choice, build 151): the game's level, EASY / NORMAL / HARD
# (game.LEVELS: how well they aim, how hard they hit, how tough they are), in options bits 1-2
LEVEL_NAMES = ("EASY", "NORMAL", "HARD")
# options bits 3-4: the station modes' time (STATION_TIMES), bit 5: growing waves, bits 6-7:
# the station (STATIONS)
OPT_GROW = 32
# LIVES (Brian, build 156 for the stations, build 182 every mode): 0 unlimited, else how many
# times each player may be destroyed in a match before they are out till the next
LIVES_CHOICES = (0, 1, 2, 3, 5)
ROUNDS_CHOICES = (1, 3, 5, 0)       # matches in a game (build 182); 0: unlimited
ROUNDS = 3
LASER_STANDARD = 255        # a laser colour: by laser type (others see enemy orange)
DRAW = 9                    # a result: nobody won (TIME, level scores; or all out at once)
LOBBY, HOST, JOIN, FLYING = 0, 1, 2, 3
REJOIN = 5                  # a JOIN that asks to be let back into the game on (build 265: a
                            # server's game left part-way; HELLO only)
SERVER = 4                  # a host with no ship (build 184, plans/SPECTATOR.md phase 2: the Pi's
                            # spectator hosts): slot 0 with no ship, its guests 1-4
SERVER_SLOT = 0             # a server's slot: the host's (players are 1 on)
SERVER_PARK = 60000.0       # a server's own (unseen) ship sits this far above the arena
COUNTDOWN = 3.0             # seconds counted down on every screen before a match starts (build 184)
NO_ID = b"\x00" * 6
HELLO_EVERY = 0.25          # seconds between HELLOs on the lobby pages
FLY_HELLO_EVERY = 1.0       # and in flight (the lobby sees who is busy)
START_FOR = 1.0             # the host repeats START this long, every START_EVERY
START_EVERY = 0.1
SEND_HZ = 15                # poses a second in flight (the link test's rate)
LOST = 3.0                  # seconds without a packet: that player's ship goes
GONE_END = 10.0             # this long without them: they have left ("... LOST")
NOTICE_FOR = 4.0            # seconds the lobby shows why a game ended
GONE = 3.0                  # on the page: seconds without a HELLO before they leave the list
NAME_LEN = 16

# ---- modes ---------------------------------------------------------------------------
DUEL, FFA, TEAMS, CTF, COOP, RAID, SCOOP, SRAID = range(8)
MODE_NAMES = ("DUEL", "FREE FOR ALL", "TEAMS", "CAPTURE FLAG", "CONVOY CO-OP", "CONVOY RAID",
              "STATION CO-OP", "STATION RAID")
MODE_NOTES = ("two players", "most kills wins", "red against blue",
              "take their flag home", "defend it from pirates", "red defends, blue raids",
              "hold it: don't let them dock", "red defends, blue raids")
MODE_MIN = (2, 2, 2, 2, 1, 2, 1, 2)     # players, the host included
MODE_MAX = (2,) + (MAX_PLAYERS,) * 7
TEAMED = (False, False, True, True, False, True, False, True)
GUARDED = (False, False, False, False, True, True, True, True)  # something to defend
RAIDED = (False, False, False, False, False, True, False, True)    # red defends, blue raids
COOPED = (False, False, False, False, True, False, True, False)    # everyone defends
STATIONED = (False, False, False, False, False, False, True, True)  # it's a station
TEAM_NAMES = ("RED", "BLUE")
TEAM_RGB = ((1, 0.25, 0.2), (0.3, 0.55, 1))
# the raids' defenders' colour (Brian, build 157: "defenders colour should be configurable",
# build 158: "Just between red and blue is ok"): 0 red (the raiders blue) or 1 blue (the
# raiders red); blue by default (Brian, build 183: "the defenders in the games should be blue")
DEFEND_COLOUR = 1
# team sizes (Brian, build 159: "Team size to be defined by the host"): ANY (players pick
# freely, at most MAX_PLAYERS) or red / defenders v blue / raiders, which caps the game at
# their sum; and "random player colour selection": PICK RANDOM puts the players on the
# teams at random when the host starts (within the sizes), CHOOSE lets each pick
SIDES_CHOICES = (None, (1, 1), (1, 2), (2, 1), (2, 2), (1, 3), (3, 1),
                 (2, 3), (3, 2), (3, 3), (4, 4))    # (build 238: up to eight players; 4 bits)
RANDOM_TEAMS = 16           # in the team set-up byte
SERVED = 64                 # and: a server's game (build 184), in every HELLO and START
FRIENDLY_FIRE = 128         # and FRIENDLY FIRE (build 219, the host's): team-mates can be hit
PARTY = 32                  # and PARTY (build 183, the host's): every player is asked for a name,
                            # ship colour and laser colour on joining, and again after GAME OVER
UNKNOWN = 2                 # a team not known yet (RANDOM, before the start)


def raid_rgb(defend_colour, t):
    """A raid team's colour: the defenders' (team 0) as chosen, the raiders' the other."""
    return TEAM_RGB[(t ^ defend_colour) & 1]
TAKEN_RGB = (0.35, 0.35, 0.4)       # a ring whose flag is away
ROCK_RGB = (0.72, 0.6, 0.45)        # Capture Flag's rocks (build 224), on screen and radar
CONVOY_RGB = (1, 0.85, 0.2)
FFA_WIN = 10
# free for all's KILLS TO WIN (build 279, Brian: "an adjustable option"), in the order they go on
# the air: the convoy options byte's bits 5-7, which only Capture Flag used (0: the old 10, so
# older devices and recorded games are right)
KILLS_CHOICES = (FFA_WIN, 3, 5, 15, 20, 25, 30, 50)
TEAM_WIN = 10
CTF_WIN = 3
RESPAWN = 5.0               # seconds dead before coming back (not a duel)
# CONVOY RAID, so the defenders aren't overwhelmed (Brian, 2026-11-25): they come back
# sooner; each raider more than there are defenders adds RAID_EXTRA_RESPAWN to the raiders'
# wait and a defender's worth of energy to the convoy; and pirate waves (if on) are
# 1 + defenders - raiders ships, none when the raiders are more
DEFEND_RESPAWN = 3.0
RAID_EXTRA_RESPAWN = 2.0
RESULT_FOR = 10.0           # seconds a match's result shows before the next
FINAL_FOR = 12.0            # and the last match's, with the game's score, before the lobby
STATE_EVERY = 0.25
NPC_EVERY = 0.1             # the host's ships' poses, ten times a second
NPC_GONE = 1.5              # a ship of the host's not heard of this long has gone
DEAD_FOR = 0.5              # a destroyed ship of the host's is sent this long (to explode)
MARK_FRAMES = 12            # rings and the station put back every this many frames (~0.5 s)
CONVOY_FRAMES = 3           # the convoy placed every this many frames (it moves slowly)

# where each side starts in the shared world: (x, y, z, nose x, y, z). A duel: host 0,
# guest 1, 8000 apart (Brian, 2026-11-25: 2000 started too close), as far as practice's
# ships come in (6000-9000), on the radar (10000), facing.
START_Z = 4000.0
START = ((0.0, 0.0, -START_Z, 0.0, 0.0, 1.0), (0.0, 0.0, START_Z, 0.0, 0.0, -1.0))
START_SPEED = 14.0          # as a new flight (Game.reset)
FFA_R = 4000.0              # free for all: round a circle this big, facing the middle
RING_Z = 5000.0             # Capture Flag: each team's ring this far from the middle
RING_R = 480                # its size (a Cobra Mk III is ~240 across)
RING_PASS = 460.0           # through it: within this of its middle
RING_BEHIND = 1500.0        # a team starts this far behind its ring
# the convoy: from CONVOY_Z0 along +z for CONVOY_TIME seconds, to a station
CONVOY_Z0 = -6000.0
CONVOY_SPEED = 80.0         # world units a second
CONVOY_TIME = 150.0         # the trip by default; the host picks (CONVOY_TIMES): the same way, faster
CONVOY_END = CONVOY_Z0 + CONVOY_SPEED * CONVOY_TIME     # where it ends: the station
CONVOY_TIMES = (90.0, 150.0, 240.0)
FIGHT_TIMES = (0.0, 180.0, 300.0, 600.0)    # the fights' TIME (build 182): OFF, 3, 5, 10 min
CONVOY_ENERGY = 1500.0      # (before build 223; now CONVOY_ENERGIES by the host's CONVOY line)
CONVOY_ENERGIES = (9000.0, 4500.0, 2250.0)  # EASY, NORMAL, HARD (Brian, 2026-12-04: NORMAL 3x)
COPT_3D = 16                # in the convoy options byte: free for all's 3D starts (build 239)
PIRATES_MAXES = (2, 4, 6, 8)    # the host's PIRATES MAX (convoy modes): the waves grow to it
PIRATES_MAX_I = 2               # 6 by default
V_STEP = 350.0              # the escorts' V (build 223, Brian: "like birds fly"): each pair this
V_OUT = 150.0               # much further back and out, the first this much more out
LEAD_CONE = 0.27            # a wave's first pirates: from ahead, within ~15 degrees of the path
FLANK_DELAY = 5.0           # and the rest this long after, from anywhere round (Brian)
# the station modes (Brian, 2026-11-25): the station at the middle of the world, slot to +z
STATION_ENERGY = 2500.0
STATION_TIMES = (120.0, 180.0, 300.0)   # how long to hold it: the host picks (2, 3 or 5 min)
DOCK_LIMIT = 3              # more than this many pirates docked: the station is lost
# the station's shield (Brian, 2026-11-25: "the shield must be destroyed before a pirate
# ship can dock"): hits take it first; while it is up the would-be dockers attack the
# station, and only with it down do they fly in to dock. Unhit for SHIELD_WAIT seconds it
# recharges SHIELD_RECHARGE a second, and those still outside go back to attacking.
STATION_SHIELD = 1000.0
SHIELD_WAIT = 5.0
SHIELD_RECHARGE = 20.0
# a defender destroyed in a station mode waits STATION_PENALTY seconds (the time penalty),
# then launches from the station: the launch tunnel (ace.py), out of the slot (Brian,
# 2026-11-25). With fixed LIVES a player out of lives stays out: all the defenders out, the station is
# lost; in a raid, all the raiders out, it is held.
STATION_PENALTY = 10.0
LAUNCH_OUT = 300.0          # launched this far out in front of the slot
# a raider docks (Brian, 2026-12-25: "was unable to dock with space station when shields were
# down"): in front of the slot and heading in, as the main game's docking B, at its DOCK_SPEED
DOCK_REACH = 80.0           # this far off the station's face, or off where touching it is a crash
DOCK_HINT = 1500.0          # nearer than this and too fast: told to slow down
DOCK_LATE = 100.0           # the host lets one in with the shield just back up this much (the radio)
GROW_EVERY = 60.0           # growing waves: one more pirate a wave each this many seconds
DOCKED = 4                  # NPCS flags: this ship docked (gone, no explosion)
# the stations to defend: (role, whose): the game's own Drum and Halo, and Elite's Coriolis
# and Dodo when its ship data is there (on the host; a player without it sees the game's own)
STATIONS = (("CORIOLIS", "own"), ("DODO", "own"), ("CORIOLIS", "elite"), ("DODO", "elite"))
WAVE_FIRST = 8.0            # the first pirates come this long after the start
WAVE_EVERY = 25.0           # and more this often
MAX_NPCS = 8
NPC_SLOTS = MAX_NPCS + 2   # in one NPCS packet: the living and a few just destroyed (fits ESP-NOW)


def start_pose(slot):
    """A duel's (x, y, z, axes) for a starting slot: level, nose along the given way."""
    x, y, z, nx, ny, nz = START[slot]
    return _pose(x, y, z, nx, ny, nz)


def _pose(x, y, z, nx, ny, nz):
    m = [0.0] * 9
    game._look(m, *game._unit(nx, ny, nz))
    return x, y, z, m


def in_game_server(p):
    """A server (heard) with a game on: its waiting room can be joined (build 265)."""
    return p.role == FLYING and bool(p.teamopt & SERVED)


def _name_bytes(name):
    b = bytes(ord(c) if 32 <= ord(c) < 127 else 63 for c in str(name).upper()[:NAME_LEN])
    return b + b" " * (NAME_LEN - len(b))


def colour_rgb(i):
    """A ship colour number as drawn (cockpit.ship_rgb)."""
    from . import cockpit
    return cockpit.ship_rgb(i)


def ship_name(g, i):
    """NET_SHIPS[i] by Elite's name if this device has it, else the Cobra Mk III."""
    return ships.play_ship(None if g is None else g.types, i)


def player_area(g, bp):
    """Another player's ship's hit area (build 240, Brian: each ship at its own size): by the
    model's size against the Cobra Mk III's, whose own (Elite's) area it keeps; Elite's areas
    don't follow size (a Worm's is an Anaconda's)."""
    c = g.types.get(ships.COBRA)
    if c is None or bp is c:
        return 0
    r = c.radius * bp.isize / c.isize
    return float(max(r * r, 400))


def team_of(mode, slot):
    """A slot's team before anyone chooses: the even slots red (0), the odd blue (1);
    0 for all with no teams. (Duel.team_of has the teams as chosen.)"""
    return slot & 1 if TEAMED[mode] else 0


def team_label(mode, t):
    """What a team is called on the pages: RED / BLUE, or in a raid what it does."""
    if RAIDED[mode]:
        return "DEFEND" if t == 0 else "RAID"
    return TEAM_NAMES[t]


def convoy_z(t, total=CONVOY_TIME):
    """Where the convoy is along its way at match time t, on a trip of total seconds."""
    return CONVOY_Z0 + (CONVOY_END - CONVOY_Z0) * (t if t < total else total) / total


def mode_times(mode):
    """The TIME choices in seconds for a mode (0: no limit)."""
    if STATIONED[mode]:
        return STATION_TIMES
    return CONVOY_TIMES if GUARDED[mode] else FIGHT_TIMES


def mode_kind(mode):
    """Settings are kept per kind of mode (a duel's LIVES 1 isn't free for all's)."""
    if mode == DUEL:
        return 0
    if STATIONED[mode]:
        return 2
    return 3 if GUARDED[mode] else 1


KIND_TIME_I = (0, 0, 1, 1)      # TIME by kind (duel, fights, stations, convoys): OFF, OFF, 3 min, 2:30
KIND_LIVES = (1, 0, 0, 0)       # LIVES by kind: a duel one (a kill ends the match), else unlimited


def time_name(secs):
    """A TIME choice as the pages show it."""
    if not secs:
        return "OFF"
    secs = int(secs)
    return "%d MIN" % (secs // 60) if secs % 60 == 0 else "%d:%02d" % (secs // 60, secs % 60)


def rounds_name(n):
    return str(n) if n else "UNLIMITED"


# free for all's 3D starts (build 239, Brian: "n, s, e, w, up, down, all facing inwards"): up to
# six players on the axes (opposites first), seven or eight on a cube's corners; FFA_R out
_AXES6 = ((0, 0, -1), (0, 0, 1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0))
_CUBE8 = ((-1, -1, -1), (1, 1, 1), (1, -1, -1), (-1, 1, 1), (-1, 1, -1), (1, -1, 1),
          (1, 1, -1), (-1, -1, 1))


def spawn_pose(mode, slot, t=0.0, team=None, mate=None, total=CONVOY_TIME, ships=4, three_d=False,
               ring_z=RING_Z):
    """Where slot starts (and comes back after being destroyed): (x, y, z, axes). team:
    its team (as chosen), mate: how many of its team have a lower slot (by default, as
    the slots alternate red, blue); ships: how many fly in this game (free for all); three_d:
    free for all's 3D starts (the host's STARTS: 3D); ring_z: Capture Flag's rings (RINGS)."""
    if mode == DUEL:
        return start_pose(slot if slot < 2 else 1)
    if team is None:
        team = slot & 1
    if mate is None:
        mate = slot >> 1
    mx = _mate_x(mate)
    if mode == FFA and three_d:         # (build 239) on the axes, or a cube's corners past six
        if ships <= 6:
            ux, uy, uz = _AXES6[slot % 6]
            k = FFA_R
        else:
            ux, uy, uz = _CUBE8[slot % 8]
            k = FFA_R / math.sqrt(3.0)
        x, y, z = ux * k, uy * k, uz * k
        return _pose(x, y, z, -x, -y, -z)
    if mode == FFA:                     # round a circle (four places; more if more play: build
        a = slot * 2 * math.pi / max(4, ships)  # 238, the game's own count, not MAX_PLAYERS)
        x, z = FFA_R * math.sin(a), -FFA_R * math.cos(a)
        return _pose(x, 0.0, z, -x, 0.0, -z)
    s = -1.0 if team == 0 else 1.0
    if mode == TEAMS:
        return _pose(mx, 0.0, s * START_Z, 0.0, 0.0, -s)
    if mode == CTF:
        return _pose(mx, 0.0, s * (ring_z + RING_BEHIND), 0.0, 0.0, -s)
    cz = 0.0 if STATIONED[mode] else convoy_z(t, total)     # the station is at the middle
    if RAIDED[mode] and team == 1:      # a raider: ahead of the convoy, off to one side
        x = mx * 6.0
        return _pose(x, 0.0, cz + 7000.0, -x, 0.0, -7000.0)
    if COOPED[mode]:
        mate = slot
    if STATIONED[mode]:
        side = (-1.0 if mate % 2 == 0 else 1.0) * (700.0 + 400.0 * (mate // 2))
        return _pose(side, 250.0, cz - 1800.0, 0.0, 0.0, 1.0)
    # the convoy's escorts (build 223, Brian): a V behind it, as birds fly, level with it and
    # facing the way it goes (to the station): pairs further back and out, left then right
    rank = 1 + mate // 2
    side = (-1.0 if mate % 2 == 0 else 1.0) * (V_OUT + V_STEP * rank)
    return _pose(side, 0.0, cz - V_STEP * rank, 0.0, 0.0, 1.0)


def _mate_x(mate):
    """A team's players side by side: -500, 500, -1500, 1500, -2500..."""
    return (-1.0 if mate % 2 == 0 else 1.0) * (500.0 + 1000.0 * (mate // 2))


_RING_BP = None


def ring_blueprint():
    """A hoop to fly through: two 12-sided rings, the inner a little smaller, four struts."""
    global _RING_BP
    if _RING_BP is None:
        n = 12
        verts = []
        for r in (RING_R, RING_R - 50):
            for k in range(n):
                a = 2 * math.pi * k / n
                verts.append((int(r * math.cos(a)), int(r * math.sin(a)), 0))
        edges = [(k, (k + 1) % n, 0, 0) for k in range(n)]
        edges += [(n + k, n + (k + 1) % n, 0, 0) for k in range(n)]
        edges += [(k, n + k, 0, 0) for k in range(0, n, 3)]
        _RING_BP = game.Blueprint(("RING", tuple(verts), tuple(edges), ((0, 0, 0),), None, "RING"))
    return _RING_BP


_STATION_BPS = {}


def _station_entry(i):
    """STATIONS[i]'s ship entry, or None if its content isn't here."""
    role, whose = STATIONS[i]
    try:
        if whose == "own":
            from .original_ships import SHIPS
        else:
            from .ship_data import SHIPS
    except ImportError:
        return None
    for e in SHIPS:
        if e[0] == role:
            return e
    return None


def available_stations():
    """The stations this device can show (STATIONS numbers): the game's own two, Elite's
    two only with its ship data."""
    out = [i for i in range(len(STATIONS)) if _station_entry(i) is not None]
    return out or [0]


def station_name(i):
    e = _station_entry(i)
    if e is None:
        return STATIONS[i][0]
    return e[5] if len(e) > 5 else e[0]


def station_blueprint(i):
    """The station to draw for STATIONS[i]: the same role from the other content if this
    device hasn't that one (a guest without Elite's data sees the game's own)."""
    if i not in _STATION_BPS:
        e = _station_entry(i) or _station_entry(i ^ 2) or _station_entry(i & 1)
        _STATION_BPS[i] = game.Blueprint(e) if e is not None else convoy_blueprint()
    return _STATION_BPS[i]


_CONVOY_BP = None


def convoy_blueprint():
    global _CONVOY_BP
    if _CONVOY_BP is None:
        from . import convoy_ship
        _CONVOY_BP = game.Blueprint(convoy_ship.SHIP)
    return _CONVOY_BP


def _round_way():
    """A pirate's way in to the station: from anywhere round it."""
    return game._unit(game._rnd(-1, 1), game._rnd(-0.5, 0.5), game._rnd(-1, 1))


def _ahead_way():
    """A convoy wave's first pirates: ahead, within LEAD_CONE of its path (build 223)."""
    return game._unit(game._rnd(-LEAD_CONE, LEAD_CONE), game._rnd(-LEAD_CONE * 0.5, LEAD_CONE * 0.5), 1.0)


def _flank_way():
    """And the rest of the wave: from any side, about level (build 223)."""
    a = game._rnd(0.0, 2 * math.pi)
    return game._unit(math.sin(a), game._rnd(-0.3, 0.3), math.cos(a))


def rock_objs(g, rocks):
    """A field's rocks (field.make) as Objs in g: marks, solid (a splinter a box), listed
    in g.field (build 224; the DEBUG test field's too, build 227). [(Rock, Obj), ...]."""
    out = []
    bps = field.blueprints()
    for rk in rocks:
        bp = bps[rk.shape]
        o = game.Obj(bp, "mark", 0.0, 0.0, 0.0)
        o.rgb = ROCK_RGB
        o.rock_r = rk.r
        o.rock_fill = rk.size != field.SMALL
        if rk.design == field.SPLINTER:
            o.box = solid_box(bp)   # long: a box, not a sphere, to bump into
        out.append((rk, o))
        g.objs.append(o)
    g.field = [o for _, o in out]
    return out


def place_rocks(g, rocks, t, f=None):
    """rocks (rock_objs) where they are in the world at match time t: all of them, or
    (f, a frame number) those whose turn it is, a few a frame (whole numbers)."""
    i = 0 if f is None else f % MARK_FRAMES
    step = 1 if f is None else MARK_FRAMES
    n = len(rocks)
    while i < n:
        rk, o = rocks[i]
        g.place_i(o, rk.x, rk.y, rk.z, rk.axes_at(t))
        i += step


def solid_box(bp):
    """bp's box in its own axes for Obj.box (build 223): (x0, x1, y0, y1, z0, z1, reach)."""
    v = bp.verts
    box = []
    for i in range(3):
        box += [min(p[i] for p in v), max(p[i] for p in v)]
    reach = int(max(abs(x) for x in box) + game.PLAYER_R + 50)
    return tuple(box) + (reach,)


class Player:
    """Someone heard: their name, colour, what they are doing, and for whom; in a
    game, their slot and ship."""

    def __init__(self, ident):
        self.id = ident
        self.name = "?"         # as shown: their own name, numbered if another has it too
        self.base = "?"         # as they sent it (Duel._number_names)
        self.colour = 0
        self.laser = LASER_STANDARD     # their laser colour (build 182)
        self.role = LOBBY
        self.mode = DUEL
        self.target = NO_ID
        self.guests = ()        # a host's guests' ids
        self.team_pref = NO_TEAM    # the team they'd like
        self.teams = (0, 1, 0, 1, 0)    # a host's: each slot's team (MAX_SLOTS)
        self.opts = OPT_PIRATES     # a host's options
        self.opts2 = 0
        self.rounds = ROUNDS
        self.defend_colour = DEFEND_COLOUR
        self.teamopt = 0        # a host's team set-up (SIDES_CHOICES number, RANDOM_TEAMS)
        self.device = DEV_BADGE     # their device (build 227, DEV_*)
        self.copt = 0               # a host's convoy options byte (COPT_3D: build 239)
        self.ship_i = 0             # their ship (NET_SHIPS, build 240)
        self.laser_i = 0            # a host's LASER (LASER_KINDS, build 240)
        self.fit_i = 0              # a host's FITTED (ships.FIT_NAMES, build 243)
        self.host_ship = 0          # a host's SHIP: 0 the players choose, else NET_SHIPS[n - 1]
        self.host_ship2 = 0         # and the second side's in a teamed mode (build 245)
        self.field = 0          # a host's FIELD (FIELD_NAMES)
        self.t = 0.0            # seconds since last heard
        self.slot = 0
        self.ship = None        # their ship in our game (an Obj, kind "player")
        self.pose = None        # (x, y, z, speed) of their last pose, whole numbers
        self.pose_m = [0] * 9   # its axes x 16384 (filled by netplay.read_pose_i)
        self.fresh = False      # a pose not yet placed (build 163: placed only then)
        self.flag_label = None  # (carrying a flag, label) as last set
        self.last_seq = None
        self.flags = 0          # their last pose's flags (netplay.FIRING, DEAD)
        self.lost = False

    def open_slots(self):
        sides = SIDES_CHOICES[self.teamopt & 15] if TEAMED[self.mode] and (self.teamopt & 15) < len(
            SIDES_CHOICES) else None
        most = sides[0] + sides[1] if sides else MAX_PLAYERS
        if 0 <= self.mode < len(MODE_MAX):  # and no more than the mode takes (a duel: 2; build 167)
            most = min(most, MODE_MAX[self.mode])
        return most - (0 if self.role == SERVER else 1) - len(self.guests)


class Duel:
    def __init__(self, link, name="JAMESON", colour=0, laser=LASER_STANDARD):
        self.link = link
        self.name = "JAMESON"
        self.colour = 0
        self.laser = LASER_STANDARD
        self.set_me(name, colour, laser)
        self.role = LOBBY       # what we are doing: LOBBY, HOST or JOIN
        self.mode = DUEL        # the game's mode (the host picks it)
        self.players = {}       # id -> Player, everyone heard lately
        self.guests = []        # hosting: the Players who joined, in order
        self.host_p = None      # joining: the host's Player
        self.start_ids = ()     # the guests' ids when the game started
        self.team_pref = NO_TEAM    # the team we'd like (team modes)
        self.pirates = True     # hosting CONVOY RAID: pirates on the raiders' side
        self.pirate_level = 1   # their skill: game.LEVELS (0 EASY, 1 NORMAL, 2 HARD)
        self.times = list(KIND_TIME_I)  # TIME: mode_times(mode)[time_i], kept per mode_kind
        self.growing = True     # and whether the waves grow
        self.station_i = 0      # and which station (STATIONS)
        self.convoy_level = 1   # the convoy's energy, CONVOY_ENERGIES (build 223: NORMAL)
        self.starts3d = False   # free for all's STARTS: 3D (build 239; the host's, copt bit 16)
        self.ship_i = 0         # our ship (NET_SHIPS, build 240), sent in every HELLO
        self.laser_i = 0        # the host's LASER (LASER_KINDS, build 240); a guest's from START
        self.fit_i = 0          # the host's FITTED (ships.FIT_NAMES, build 243): where they go
        self.host_ship = 0      # the host's SHIP (build 243): 0 the players choose, else
                                # NET_SHIPS[n - 1] for everyone (team 0's in a teamed mode)
        self.host_ship2 = 0     # team 1's SHIP in a teamed mode (build 245, Brian: "select both
                                # ships on team modes, convoy and station protect modes")
        self.pmax_i = PIRATES_MAX_I     # PIRATES MAX (PIRATES_MAXES)
        self.livess = list(KIND_LIVES)  # LIVES (LIVES_CHOICES; 0: unlimited), per mode_kind
        self.rounds = ROUNDS    # ROUNDS: matches in a game (0: unlimited)
        self.kills_to_win = FFA_WIN     # free for all's KILLS TO WIN (build 279)
        self.defend_colour = DEFEND_COLOUR  # a raid's defenders' colour: 0 red, 1 blue (raid_rgb)
        self.sides_i = 0        # team modes: team sizes (SIDES_CHOICES), 0 ANY
        self.random_teams = False   # and PICK: RANDOM
        self.party_on = False   # PARTY: everyone asked for name and colours (the host's choice)
        self.party_game = False     # the game started (or being joined) is a party one
        self.rejoining = False  # waiting room (build 265): asking to be let back in (REJOIN)
        self.left_out = False   # we left a game out of it (disqualified, no lives): no way back
        self.waiting = []       # a server's waiting room (build 265): who asked to join while
                                # a game was on, in that order; the next lobby's guests first
        self.ff_on = False      # FRIENDLY FIRE (build 219, the host's choice; off as before)
        self.device = getattr(config, "device_type", DEV_BADGE)   # ours (build 227)
        self.field_pick = 0     # the HOSTING page's FIELD (build 227): DENSE if every player can
        self.field_size = 0     # this game's (FIELD_NAMES; field.make's dense)
        self.rings_pick = int(RING_Z)   # the HOSTING page's RINGS (build 261), a distance: the
                                        # presets (RING_DISTANCES), or a server's own (build 262)
        self.ring_dist = int(RING_Z)    # this game's (sent with FIELD)
        self.field_seed = 0     # Capture Flag's rocks: the host's seed (build 224, field.py),
        self.field = []         # sent in START; the field made from it at the game's start
        self.ff_game = False    # the game started (or being joined) has it
        self.wants_launch = False   # destroyed, penalty served: ace shows the launch tunnel
        self.is_server = False  # hosting with no ship (hosts/pi/server.py; never on a badge)
        self.hslot = 0          # the host's slot in a game: always 0
        self.served = False     # a server's game (we are its server or a guest): its slot 0 has no ship
        self.count_t = 0.0      # the countdown before a match (COUNTDOWN), while > 0
        self.opening = ""       # what the match opens with ("RED TEAM"), shown over the countdown
        self.dock_t = 0.0       # docked with the station (a raider): held at our start, while > 0
        self.held = False       # our ship held (frozen()): harmless meanwhile (_hold)
        self.god_was = False
        self.teams = [0, 1, 0, 1, 0]    # in a game: each slot's team (MAX_SLOTS)
        self.roster = {}        # in a game: slot -> Player, everyone but us
        self.by_id = {}         # and id -> Player
        self.go = False         # START said (by us as host, or to us as guest): fly
        self.slot = 0
        self.flying = False
        self.hello_t = 0.0
        self.start_t = 0.0      # host: how long START is still repeated
        self.start_gap = 0.0
        self.results_out = []   # a server: the RESULTS packets it is repeating (build 221)
        self.results_t = 0.0
        self.results_gap = 0.0
        self.results = None     # ours from the server at the game's end: (kills, deaths,
                                # rating, score, awards mask), for the YOUR RESULTS page
        self.buf = bytearray(netplay.SIZE)     # made once: no garbage per packet
        self.hello = bytearray(struct.calcsize(FMT))
        self.pkt = bytearray(struct.calcsize(MISSILE_FMT))     # combat packets, made once
        self.state_buf = bytearray(struct.calcsize(STATE_FMT))
        self.npc_buf = bytearray(struct.calcsize(NPCS_HEAD) + NPC_SIZE * (NPC_SLOTS))
        self.seq = 0
        self.send_t = 0.0
        self.g = None           # the Game while flying (hits and missiles arrive any time)
        self.missile_n = 0      # numbers for our missiles
        self.ghosts = {}        # number -> our missile's harmless copy, till they say GONE
        self.incoming = {}      # (slot, number) -> their missile, flown here at us
        self.watched = {}       # (slot, number) -> a harmless copy of someone's missile at
                                # someone else, till its target says GONE (2026-12-09, Brian)
        self.seen_missiles = []     # (sender, number) already launched here (repeats ignored)
        self.dead_here = False  # we are destroyed (counted once)
        self.kills = 0          # a duel: times we destroyed them, and they us
        self.deaths = 0
        self.round = 1
        self.wins = [0] * MAX_SLOTS     # matches won this game: by slot, or by team ([0], [1])
        self._game_tally()
        self.final = False      # the match being played (or whose result shows) is the last
        self.ended = None       # why the game ended for us: the game goes back
        self.notice = None      # to the lobby, which shows this for NOTICE_FOR seconds
        self.notice_t = 0.0
        self._match_reset()

    def _match_reset(self):
        """A new match's score, flags and convoy (everything the host decides)."""
        self.match = getattr(self, "match", 0)
        self.result = 0         # 0 playing; 1 + team won; 10 + slot won (free for all)
        self.result_t = 0.0
        self.mtime = 0.0        # seconds since the match started
        self.scores = [0] * MAX_SLOTS   # per slot: kills, captures or pirates destroyed
        self.team = [0, 0]
        self.carrier = [NOBODY, NOBODY]     # who has each team's flag
        self.hp = 255           # the convoy's (or station's) energy, 0-255
        self.docked = 0         # the station modes: pirates that have docked
        self.out = set()        # LIVES: the slots out of lives this match
        self.dq = set()         # and those that left the playing field (DQ_SRC; build 231)
        self.edge = 0           # DENSE: 0 inside, 1 near the edge, 2 outside it
        self.edge_t = EDGE_TIME     # outside: seconds left to come back
        self.edge_n = -1        # (the count last said)
        self.lives_lost = [0] * MAX_SLOTS   # and how many times each has been destroyed
        self.my_deaths = 0      # times our own ship was destroyed this round (the end screen)
        self.my_kills = 0       # players we destroyed this round (not team-mates; build 217)
        self.shield_b = 255     # and the station's shield, 0-255 (STATE)
        self.shield = self.shield_max = STATION_SHIELD  # the host's, in energy
        self.shield_quiet = 0.0     # host: seconds since the station was last hit
        self.last_energy = None     # host: its energy last frame (to see hits)
        self.respawn_t = 0.0
        self.last_by = NOBODY   # who last hurt us, and how long ago
        self.last_by_t = 99.0
        self.death_no = getattr(self, "death_no", 0)
        self.seen_kills = []
        self.claim_no = getattr(self, "claim_no", 0)
        self.seen_claims = []
        self.state_t = 0.0
        self.npc_t = 0.0
        self.wave_t = WAVE_FIRST
        self.wave_n = 0         # host: waves sent this match (convoy modes: each one more pirate)
        self.flank_n = 0        # host: pirates of this wave still to come from round about,
        self.flank_t = 0.0      # in this long (build 223)
        self.npcs = {}          # host: id -> its ship; others: id -> the ship drawn ("npc")
        self.npc_seen = {}      # others: id -> seconds since its pose
        self.npc_dead = []      # host: [id, type, world pose, seconds] of ships just destroyed
        self.npc_n = 0
        self.npc_missiles = {}  # host: (slot, number) -> a missile flown for a guest at its ship
        self.marks = []         # rings and the station (kind "mark")
        self.rings = [None, None]
        self.convoy = None
        self.rocks = []         # Capture Flag's rocks in the game: (field.Rock, its Obj)
        self.ring_rel = None    # how far we were through each ring's plane last frame
        self.hud_t = 0.0
        self.hud_cache = None
        self.rows = ()

    @property
    def time_i(self):
        return self.times[mode_kind(self.mode)]

    @time_i.setter
    def time_i(self, i):
        self.times[mode_kind(self.mode)] = i

    @property
    def lives(self):
        return self.livess[mode_kind(self.mode)]

    @lives.setter
    def lives(self, n):
        self.livess[mode_kind(self.mode)] = n

    def team_of(self, slot):
        """A slot's team in this game (as chosen in the lobby); 0 for all with no teams."""
        return self.teams[slot] & 1 if TEAMED[self.mode] and slot < MAX_SLOTS else 0

    def seat(self):
        """How many places our hosting takes: 1 (we play), 0 (a server: no ship)."""
        return 0 if self.is_server else 1

    def hosting(self):
        """In a game: we do the host's work (scores, pirates, the convoy, STATE)."""
        return self.slot == self.hslot

    def _side_out(self, team):
        """Every player on team (still here) is out: of lives, or left the field."""
        if not self.lives and not self.dq:
            return False
        slots = self._slots()
        side = [s for s in slots if self.team_of(s) == team]
        return bool(side) and all(self._is_out(s) for s in side)

    def _counts(self):
        """(defenders, raiders): how many players on each team now (us included)."""
        n = [0, 0]
        if not self.is_server:
            n[self.team_of(self.slot)] += 1
        for s in self.roster:
            n[self.team_of(s)] += 1
        return n[0], n[1]

    def _mate(self, slot):
        """How many of slot's team have a lower slot: where it starts in the line."""
        t = self.team_of(slot)
        return sum(1 for s in range(1 if self.served else 0, slot) if self.team_of(s) == t)

    def set_me(self, name, colour, laser=None):
        """The player's name, ship colour and (if given) laser colour, sent in every HELLO."""
        self.my_name = self.name = str(name).upper()[:NAME_LEN] or "JAMESON"
        self.colour = colour if isinstance(colour, int) and 0 <= colour < 32 else 0
        if laser is not None:
            self.laser = laser if isinstance(laser, int) and 0 <= laser < 32 else LASER_STANDARD
        self.hello_t = 0.0
        if hasattr(self, "players"):
            self._number_names()

    def _number_names(self):
        """Two or more players with one name (two JAMESONs, the default) are told apart
        as NAME 2, NAME 3... (Brian, 2026-11-25). In a game (joined and accepted, or
        hosting with guests), by its order: the host, then the guests as they joined,
        which every one of them has from the host, so all agree, and a newcomer, coming
        last, renames nobody (build 168; build 166 kept what each badge had, so two
        could both be JAMESON). Everyone else by radio address, numbered round the game's
        names. Not while flying."""
        if self.flying:
            return
        me = self.link.id
        game_order = []         # (base, Player or None for us), in the game's order
        if self.role == HOST and self.guests:
            game_order.append((self.my_name, None))
            for p in self.guests:
                game_order.append((p.base, p))
        elif self.role == JOIN and self.accepted():
            h = self.host_p
            game_order.append((h.base, h))
            for g in h.guests:
                if g == me:
                    game_order.append((self.my_name, None))
                elif g in self.players:
                    p = self.players[g]
                    game_order.append((p.base, p))
        rest = []
        if not game_order:
            rest.append((me, self.my_name, None))
        for p in self.players.values():
            if p.t < GONE and not any(q is p for _, q in game_order):
                rest.append((p.id, p.base, p))
        rest.sort(key=lambda e: e[0])
        taken = set()
        for base, p in game_order + [(b, p) for _, b, p in rest]:
            n = 1
            shown = base
            while shown in taken:
                n += 1
                shown = base[:NAME_LEN - 2] + " " + str(n)
            taken.add(shown)
            if p is None:
                if self.name != shown:
                    self.name = shown
            elif p.name != shown:
                p.name = shown

    @property
    def other(self):
        """The one other player (a duel; the first guest, or the host)."""
        if self.flying:
            for s in sorted(self.roster):
                return self.roster[s]
            return None
        if self.role == JOIN:
            return self.host_p
        return self.guests[0] if self.guests else None

    # ---- what the pages show ---------------------------------------------------------

    def hosts(self):
        """Games we could join: players hosting with room (or with us already in), and
        servers with a game on (build 265: their waiting room, for the next game)."""
        me = self.link.id
        return [p for p in self.lobby() if ((p.role == HOST or p.role == SERVER)
                and (p.open_slots() > 0 or me in p.guests)) or in_game_server(p)]

    def waiting_room(self):
        """Joining a server with a game on (build 265): True while we wait for the next."""
        h = self.host_p
        return self.role == JOIN and h is not None and h.t < GONE and in_game_server(h)

    def can_rejoin(self):
        """In a server's waiting room, the game we left still on and we weren't out of it:
        C asks to be let back in (build 265)."""
        return (self.waiting_room() and not self.left_out and not self.rejoining
                and self.link.id in self.host_p.guests)

    def rejoin(self):
        """Ask the server to let us back into its game (REJOIN in our HELLO)."""
        if self.can_rejoin():
            self.rejoining = True
            self.hello_t = 0.0

    def waiters(self):
        """In a waiting room: everyone heard waiting for our server's next game, us too."""
        h = self.host_p
        if h is None:
            return []
        return [p for p in self.lobby() if p.role == JOIN and p.target == h.id]

    def lobby(self):
        """Everyone else heard lately (on the lobby pages or flying), by name."""
        return sorted((p for p in self.players.values() if p.t < GONE), key=lambda p: p.name)

    def accepted(self):
        """Joining: True once our host lists us among its guests."""
        o = self.host_p
        return (o is not None and self.role == JOIN and o.t < GONE
                and (o.role == HOST or o.role == SERVER) and self.link.id in o.guests)

    def party(self):
        """Who is in the game we host or joined, in slot order:
        [(name, colour, slot, team)]."""
        if self.role == HOST:
            teams = self.lobby_teams()
            out = [(self.name, self.colour, 0, teams[0])] if self.seat() else []
            out += [(p.name, p.colour, i + 1, teams[i + 1]) for i, p in enumerate(self.guests)]
            return out
        h = self.host_p
        if h is None:
            return []
        served = h.role == SERVER or h.teamopt & SERVED     # a server takes no place
        out = [] if served else [(h.name, h.colour, 0, h.teams[0])]
        for i, gid in enumerate(h.guests):
            if gid == self.link.id:
                out.append((self.name, self.colour, i + 1, h.teams[i + 1]))
            else:
                p = self.players.get(gid)
                out.append((p.name if p is not None else "?", p.colour if p is not None else 0,
                            i + 1, h.teams[i + 1]))
        return out

    def ships_i(self):
        """Each player's own ship (NET_SHIPS number), in party()'s order as devices(); None
        if not known (build 243, the server's lobby)."""
        if self.role == HOST:
            out = [self.ship_i] if self.seat() else []
            return out + [p.ship_i for p in self.guests]
        h = self.host_p
        if h is None:
            return []
        served = h.role == SERVER or h.teamopt & SERVED
        out = [] if served else [h.ship_i]
        for gid in h.guests:
            if gid == self.link.id:
                out.append(self.ship_i)
            else:
                p = self.players.get(gid)
                out.append(p.ship_i if p is not None else None)
        return out

    def devices(self):
        """Each player's device (DEV_*), in party()'s order (build 238: the lobbies' tags)."""
        if self.role == HOST:
            out = [self.device] if self.seat() else []
            return out + [p.device for p in self.guests]
        h = self.host_p
        if h is None:
            return []
        served = h.role == SERVER or h.teamopt & SERVED
        out = [] if served else [h.device]
        for gid in h.guests:
            if gid == self.link.id:
                out.append(self.device)
            else:
                p = self.players.get(gid)
                out.append(p.device if p is not None else None)
        return out

    def sides(self):
        """The team sizes the host set: (red / defenders, blue / raiders), or None (ANY)."""
        return SIDES_CHOICES[self.sides_i] if TEAMED[self.mode] else None

    def most_players(self):
        s = self.sides()
        most = s[0] + s[1] if s else MAX_PLAYERS
        return min(most, MODE_MAX[self.mode])   # (build 167: a duel took four)

    def _trim_guests(self):
        """Hosting: a mode or sides with fewer places: the first guests keep theirs."""
        n = self.most_players() - self.seat()
        if len(self.guests) > n:
            self.guests = self.guests[:n]

    def teamopt(self):
        return ((self.sides_i & 15) | (RANDOM_TEAMS if self.random_teams else 0)
                | (PARTY if self.party_on else 0) | (SERVED if self.is_server else 0)
                | (FRIENDLY_FIRE if self.ff_on else 0))

    def _take_teamopt(self, b):
        self.sides_i = (b & 15) if (b & 15) < len(SIDES_CHOICES) else 0
        self.random_teams = bool(b & RANDOM_TEAMS)
        self.party_game = bool(b & PARTY)   # (our own PARTY, for hosting, is left alone)
        self.ff_game = bool(b & FRIENDLY_FIRE)  # (and our own FRIENDLY FIRE)

    def host_party(self):
        """Joining: the host we asked is having a party (ask us who we are)."""
        h = self.host_p
        return self.role == JOIN and h is not None and bool(h.teamopt & PARTY)

    def set_party(self, on):
        """The HOSTING page's PARTY line (Brian, build 183)."""
        self.party_on = bool(on)
        self.hello_t = 0.0

    def set_ff(self, on):
        """The HOSTING page's FRIENDLY FIRE line (build 219): team-mates' ships are targets."""
        self.ff_on = bool(on)
        self.hello_t = 0.0


    def dense_ok(self):
        """Every player can draw a DENSE field (build 227): us (unless a server, with no
        ship) and every guest on a DENSE_DEVICES device."""
        if not self.is_server and self.device not in DENSE_DEVICES:
            return False
        for p in self.guests:
            if p.device not in DENSE_DEVICES:
                return False
        return True

    def rocks_ok(self):
        """Every player can draw rocks (build 235): us (unless a server) and every guest on a
        ROCK_DEVICES device; a badge or a Tufty in the game: no field."""
        if not self.is_server and self.device not in ROCK_DEVICES:
            return False
        for p in self.guests:
            if p.device not in ROCK_DEVICES:
                return False
        return True

    def huge_ok(self):
        """Every player can draw HUGE (build 237): us and every guest on a HUGE_DEVICES device,
        a server too (it draws every rock, in several views)."""
        if self.device not in HUGE_DEVICES:
            return False
        for p in self.guests:
            if p.device not in HUGE_DEVICES:
                return False
        return True

    def field_now(self):
        """The field a game started now would have: the FIELD picked if every player can draw
        it, else the biggest below it they can (HUGE, DENSE, NORMAL), NONE if some can't draw
        rocks at all."""
        if self.mode != CTF:
            return 0
        if not self.rocks_ok():
            return FIELD_NONE
        pick = self.field_pick
        if pick == FIELD_HUGE and not self.huge_ok():
            pick = 1
        if pick == 1 and not self.dense_ok():
            return 0
        return pick

    def can_dense(self):
        """The HOSTING page shows FIELD: Capture Flag, hosted on a device that can draw rocks
        (or a server)."""
        return self.mode == CTF and (self.is_server or self.device in ROCK_DEVICES)

    def ring_z(self):
        """How far each of this game's Capture Flag rings is from the middle (RINGS)."""
        return float(self.ring_dist)

    def step_rings(self, step=1):
        """Left / right on RINGS: NEAR, NORMAL, FAR round; a server (build 262) any distance
        from RING_MIN to RING_MAX in RING_STEPs."""
        if self.is_server:
            z = self.rings_pick + step * RING_STEP
            self.rings_pick = max(RING_MIN, min(RING_MAX, z - (z - RING_MIN) % RING_STEP))
            return
        code = ring_code(self.rings_pick)[0]
        if code == RING_CUSTOM:         # (a server's distance: the nearest preset)
            code = min(range(len(RING_DISTANCES)), key=lambda i: abs(RING_DISTANCES[i] - self.rings_pick))
        else:
            i = RING_ORDER.index(code)
            code = RING_ORDER[(i + step) % len(RING_ORDER)]
        self.rings_pick = int(RING_DISTANCES[code])

    def rings_text(self):
        code = ring_code(self.rings_pick)[0]
        if self.is_server:
            return "RINGS: %d" % self.rings_pick + (
                "" if code == RING_CUSTOM else " (" + RING_NAMES[code] + ")")
        return "RINGS: " + ("%d" % self.rings_pick if code == RING_CUSTOM else RING_NAMES[code])

    def make_field(self):
        """This game's rocks from the host's seed, FIELD and RINGS (none outside Capture Flag)."""
        if self.mode != CTF or self.field_size == FIELD_NONE:
            return []
        return field.make(self.field_seed, self.field_size, int(self.ring_z()))

    def step_field(self, step=1):
        i = FIELD_ORDER.index(self.field_pick)
        self.field_pick = FIELD_ORDER[(i + step) % len(FIELD_ORDER)]

    def field_text(self):
        """The FIELD line: rocks wait for every player to be on a Pi or a computer
        (ROCK_DEVICES), DENSE for every player on a Pi 4 / 5 or a computer (DENSE_DEVICES)."""
        if self.field_pick != FIELD_NONE and not self.rocks_ok():
            return "FIELD: NONE (NOT ALL PIS)"
        if self.field_pick == FIELD_HUGE and not self.huge_ok():
            return "FIELD: HUGE (NOT ALL PI 5S)"
        if self.field_pick == 1 and not self.dense_ok():
            return "FIELD: NOT ALL PIS"
        return "FIELD: " + FIELD_NAMES[self.field_pick]
    def friendly_fire(self):
        """The game being flown lets team-mates hit each other."""
        return self.ff_game

    def step_sides(self, step):
        self.sides_i = (self.sides_i + step) % len(SIDES_CHOICES)
        self._trim_guests()
        self.hello_t = 0.0

    def set_random_teams(self, on):
        self.random_teams = bool(on)
        self.hello_t = 0.0

    def lobby_teams(self, final=False):
        """Hosting: each slot's team, four, slot 0 (us) first: as its player chose if that
        team has room (SIDES), or else the team with more room (red if level). With PICK
        RANDOM: UNKNOWN until final (the start), then at random within the sizes."""
        prefs = ([self.team_pref] if self.seat() else []) + [p.team_pref for p in self.guests]
        sides = self.sides()
        room = list(sides) if sides else [MAX_PLAYERS, MAX_PLAYERS]
        if self.random_teams and TEAMED[self.mode]:
            n = len(prefs)
            if not final:
                return [UNKNOWN] * MAX_SLOTS
            # how many red: as near the sizes' share as fits, at least one on each side
            k0 = int(n * room[0] / float(room[0] + room[1]) + 0.5) if sides else (n + 1) // 2
            k0 = max(max(1, n - room[1]), min(k0, room[0], n - 1)) if n > 1 else 1
            order = list(range(n))
            for i in range(n - 1, 0, -1):       # shuffle (MicroPython has no random.shuffle)
                j = random.randint(0, i)
                order[i], order[j] = order[j], order[i]
            teams = [1] * n
            for s_ in order[:k0]:
                teams[s_] = 0
            if not self.seat():
                teams = [0] + teams     # (slot 0, the server: no team)
            return teams + [0] * (MAX_SLOTS - len(teams))
        teams = []
        for pref in prefs:
            if (pref == 0 or pref == 1) and room[pref] > 0:
                t = pref
            else:
                t = 0 if room[0] >= room[1] else 1
            room[t] -= 1
            teams.append(t)
        if not self.seat():
            teams = [0] + teams         # (slot 0, the server: no team)
        while len(teams) < MAX_SLOTS:
            teams.append(0 if room[0] >= room[1] else 1)
            room[teams[-1]] -= 1
        return teams

    def my_team(self):
        """The team we are on in the lobby (as the host has it), None (no teams), or
        UNKNOWN (PICK RANDOM: till the start)."""
        if self.role == HOST:
            return self.lobby_teams()[0] if TEAMED[self.mode] and self.seat() else None
        h = self.host_p
        if h is None or not TEAMED[h.mode] or self.link.id not in h.guests:
            return None
        return h.teams[1 + h.guests.index(self.link.id)]

    def choose_team(self, t):
        """Ask for team t (0 red / defend, 1 blue / raid); the host takes it."""
        self.team_pref = t & 1
        self.hello_t = 0.0

    def set_pirates(self, on):
        self.pirates = bool(on)
        self.hello_t = 0.0

    def options(self):
        """The host's options as one byte (HELLO and START)."""
        return ((OPT_PIRATES if self.pirates else 0) | (self.pirate_level << 1) | (self.time_i << 3)
                | (OPT_GROW if self.growing else 0) | (self.station_i << 6))

    def copt(self):
        """The host's convoy options as one byte (build 223, HELLO and START), and free for
        all's STARTS: 3D (build 239)."""
        b = (self.convoy_level & 3) | ((self.pmax_i & 3) << 2) | (COPT_3D if self.starts3d else 0)
        if self.mode == FFA:        # (Capture Flag has its RINGS there: _say)
            b |= KILLS_CHOICES.index(self.kills_to_win) << COPT_KILLS_SHIFT
        return b

    def _take_copt(self, b):
        self.convoy_level = min(2, b & 3)
        self.pmax_i = (b >> 2) & 3
        self.starts3d = bool(b & COPT_3D)
        if self.mode == FFA:
            self.kills_to_win = kills_from(b)

    def set_ship_i(self, i):
        """Our ship (NET_SHIPS, build 240), sent in every HELLO."""
        self.ship_i = i if isinstance(i, int) and 0 <= i < len(NET_SHIPS) else 0
        self.hello_t = 0.0

    def step_fit(self, step):
        """The host's FITTED line (build 243): where everyone's lasers go (ships.FIT_NAMES)."""
        self.fit_i = (self.fit_i + step) % len(ships.FIT_NAMES)
        self.hello_t = 0.0

    def step_host_ship(self, step, team=0):
        """The host's SHIP line (build 243): PLAYERS CHOOSE, or one of NET_SHIPS for everyone;
        in a teamed mode one line a side (build 245): team 1's is host_ship2."""
        n = len(NET_SHIPS) + 1
        if team:
            self.host_ship2 = (self.host_ship2 + step) % n
        else:
            self.host_ship = (self.host_ship + step) % n
        self.hello_t = 0.0

    def host_ship_name(self, team=0):
        """The SHIP line's value: PLAYERS CHOOSE or the ship (by Elite's name)."""
        h = self.host_ship2 if team else self.host_ship
        return NET_SHIPS[h - 1] if h else "PLAYERS CHOOSE"

    def host_ship_label(self, team=0):
        """The SHIP line's name: SHIP, or in a teamed mode the side's (RED SHIP, RAID SHIP)."""
        if not TEAMED[self.mode]:
            return "SHIP"
        return team_label(self.mode, team) + " SHIP"

    def ship_of(self, ship_i, team=0):
        """The ship a player flies: the host's for their side (everyone's with no teams) if it
        picked one, else their own."""
        h = self.host_ship2 if (team and TEAMED[self.mode]) else self.host_ship
        return h - 1 if h else ship_i

    def step_laser_kind(self, step):
        """The host's LASER line (build 240): PULSE / BEAM / MILITARY / MINING for everyone."""
        self.laser_i = (self.laser_i + step) % len(LASER_KINDS)
        self.hello_t = 0.0

    def set_starts3d(self, on):
        """The STARTS line (free for all, build 239): RING or 3D."""
        self.starts3d = bool(on)
        self.hello_t = 0.0

    def step_convoy(self, step):
        """The CONVOY line: EASY / NORMAL / HARD (its energy)."""
        self.convoy_level = (self.convoy_level + step) % len(CONVOY_ENERGIES)
        self.hello_t = 0.0

    def step_pmax(self, step):
        """The PIRATES MAX line: 2 / 4 / 6 / 8."""
        self.pmax_i = (self.pmax_i + step) % len(PIRATES_MAXES)
        self.hello_t = 0.0

    def pirates_max(self):
        return PIRATES_MAXES[self.pmax_i]

    def _take_options(self, opts):
        self.pirates = bool(opts & OPT_PIRATES)
        self.pirate_level = min(2, (opts >> 1) & 3)
        self.time_i = min(len(mode_times(self.mode)) - 1, (opts >> 3) & 3)
        self.growing = bool(opts & OPT_GROW)
        self.station_i = (opts >> 6) & 3

    def step_defend_colour(self, step=1):
        """Left / right on the DEFENDERS line: red or blue."""
        self.defend_colour ^= 1
        self.hello_t = 0.0

    def team_rgb(self, t):
        """Team t's colour in this game (a raid's as the host chose, raid_rgb)."""
        if RAIDED[self.mode]:
            return raid_rgb(self.defend_colour, t)
        return TEAM_RGB[t]

    def step_lives(self, step):
        """Left / right on the LIVES line: UNLIMITED, 1, 2, 3, 5."""
        i = LIVES_CHOICES.index(self.lives) if self.lives in LIVES_CHOICES else 0
        self.lives = LIVES_CHOICES[(i + step) % len(LIVES_CHOICES)]
        self.hello_t = 0.0

    def step_kills(self, step):
        """Left / right on free for all's KILLS TO WIN: 3 to 50 (build 279)."""
        up = sorted(KILLS_CHOICES)
        self.kills_to_win = up[(up.index(self.kills_to_win) + step) % len(up)]
        self.hello_t = 0.0

    def win_kills(self):
        """The kills that win a round (FREE FOR ALL, DUEL)."""
        return self.kills_to_win if self.mode == FFA else FFA_WIN

    def _round_say(self):
        """What a round starts with: ROUND 2, in free for all with its KILLS TO WIN."""
        s = "ROUND %d" % (self.match + 1)
        return s + ": FIRST TO %d" % self.win_kills() if self.mode == FFA else s

    def step_rounds(self, step):
        """Left / right on the ROUNDS line: 1, 3, 5, UNLIMITED."""
        i = ROUNDS_CHOICES.index(self.rounds) if self.rounds in ROUNDS_CHOICES else 0
        self.rounds = ROUNDS_CHOICES[(i + step) % len(ROUNDS_CHOICES)]
        self.hello_t = 0.0

    def lives_left(self, slot=None):
        """How many more times slot (us) may be destroyed this match; None if unlimited."""
        if not self.lives:
            return None
        return max(0, self.lives - self.lives_lost[self.slot if slot is None else slot])

    def launches(self):
        """True if we come back by launching from the station (a station mode's defender)."""
        return STATIONED[self.mode] and self.team_of(self.slot) == 0

    def launched(self, g):
        """ace: the launch tunnel is over: out of the station's slot, into the fight."""
        self.wants_launch = False
        self._respawn(g, launch=True)

    def step_time(self, step):
        self.time_i = (self.time_i + step) % len(mode_times(self.mode))
        self.hello_t = 0.0

    def time_limit(self):
        """This mode's TIME in seconds (0: none)."""
        t = mode_times(self.mode)
        return t[min(self.time_i, len(t) - 1)]

    def set_growing(self, on):
        self.growing = bool(on)
        self.hello_t = 0.0

    def step_station(self, step):
        """Left / right on the STATION line: through the stations this device has."""
        have = available_stations()
        i = have.index(self.station_i) if self.station_i in have else 0
        self.station_i = have[(i + step) % len(have)]
        self.hello_t = 0.0

    def guard_time(self):
        """How long the defenders must hold out: the convoy's trip, or the station's time."""
        return self.time_limit() if GUARDED[self.mode] else CONVOY_TIME

    def dock_target(self, o):
        """Game: the station a docking pirate (o.net_prey "dock") is making for, or None:
        none while its shield is up."""
        c = self.convoy
        if (o.net_prey == "dock" and STATIONED[self.mode] and c is not None and not c.dead
                and self.shield_b == 0):
            return c
        return None

    def raiding(self):
        """We are a raider in STATION RAID: we may dock with the station."""
        return self.mode == SRAID and not self.is_server and self.team_of(self.slot) == 1

    def _shield_say(self, was, now):
        if now == 0 and was > 0:
            return "SHIELDS DOWN: DOCK NOW" if self.raiding() else "STATION SHIELDS DOWN"
        if now > 0 and was == 0:
            return "STATION SHIELDS UP"
        return None

    def _shield_step(self, g, c, dt):
        """Host: the station's shield takes its hits first, recharges when it has been
        left alone, and sends the would-be dockers in only while it is down. The shield
        is part of the station's energy (c.energy = its own + the shield): whatever hits
        it, in any part of the game, takes the shield first, and it is destroyed only
        with both gone (a hit bigger than its own energy left can't destroy it while the
        shield holds)."""
        if self.last_energy is None:
            self.last_energy = c.energy
        lost = self.last_energy - c.energy
        if lost > 0:
            self.shield_quiet = 0.0
            if self.shield > 0:
                self.shield -= lost if lost < self.shield else self.shield
        else:
            self.shield_quiet += dt
            if self.shield_quiet >= SHIELD_WAIT and self.shield < self.shield_max:
                add = SHIELD_RECHARGE * dt
                if add > self.shield_max - self.shield:
                    add = self.shield_max - self.shield
                self.shield += add
                c.energy += add
        self.last_energy = c.energy
        sb = 0 if self.shield <= 0 else max(1, int(self.shield * 255 / self.shield_max))
        if sb != self.shield_b:
            say = self._shield_say(self.shield_b, sb)
            if say:
                g.say(say, 2.5)
                self.state_t = 0.0      # tell everyone at once
            self.shield_b = sb
            self.hud_cache = None
        down = sb == 0
        for o in self.npcs.values():
            if not o.net_docker or o.dead:
                continue
            if down and (o.state == "attack" or o.state == "break") and o.net_prey == "c":
                o.state = "trade"       # in to dock
                o.net_prey = "dock"
                o.prey = None
            elif not down and o.state == "trade":
                o.state = "attack"      # shields up again: back to battering it
                o.net_prey = "c"
                o.prey = None

    def hull(self, c):
        """The convoy's or station's own energy: a station's without its shield (the host's)."""
        return c.energy - self.shield if STATIONED[self.mode] and self.shield > 0 else c.energy

    def pirates_setting(self):
        """The PIRATES line: -1 off, else their level (0-2)."""
        return self.pirate_level if (self.pirates or not RAIDED[self.mode]) else -1

    def step_pirates(self, step):
        """Left / right on the PIRATES line: through OFF (a raid only), EASY, NORMAL, HARD."""
        first = -1 if RAIDED[self.mode] else 0
        v = self.pirates_setting() + step
        if v > 2:
            v = first
        elif v < first:
            v = 2
        self.pirates = v >= 0
        if v >= 0:
            self.pirate_level = v
        self.hello_t = 0.0

    def can_start(self):
        """Hosting: (True, "") if the mode can start with these players, else (False, why)."""
        n = self.seat() + len([p for p in self.guests if p.t < GONE])
        if n < MODE_MIN[self.mode]:
            return False, "needs %d players" % MODE_MIN[self.mode]
        if n > MODE_MAX[self.mode]:
            return False, "%d players only" % MODE_MAX[self.mode]
        if TEAMED[self.mode]:
            if n > self.most_players():
                return False, "%d players only" % self.most_players()
            if n < 2:
                return False, "a player on each team"
            off = 0 if self.seat() else 1   # (a server's players are slots 1 on)
            teams = self.lobby_teams()[off:off + n]
            if not self.random_teams and (0 not in teams or 1 not in teams):
                return False, "a player on each team"
        return True, ""

    # ---- the lobby -------------------------------------------------------------------

    def host(self, mode=None):
        """Host a game: wait for guests (a server: its waiting room's first, build 265)."""
        self.role = HOST
        if mode is not None:
            self.mode = mode
        room = self.most_players() - self.seat()
        self.guests = [p for p in self.waiting if p.t < GONE][:max(0, room)]
        self.waiting = []
        self.host_p = None
        self.go = False
        self.hello_t = 0.0      # say so at once

    def set_mode(self, mode):
        self.mode = mode % len(MODE_NAMES)
        self._trim_guests()
        self.hello_t = 0.0

    def join(self, p):
        """Ask to join host p (a Player from hosts())."""
        self.role = JOIN
        self.host_p = p
        self.guests = []
        self.waiting = []
        self.rejoining = False
        self.go = False
        self.hello_t = 0.0

    def leave(self):
        """Back to the lobby (stop hosting, or stop waiting for a host)."""
        self.role = LOBBY
        self.guests = []
        self.host_p = None
        self.go = False
        self.hello_t = 0.0

    def start_game(self):
        """The host presses start: START to the guests, then fly. False if it can't."""
        if self.role != HOST or not self.can_start()[0]:
            return False
        self.guests = [p for p in self.guests if p.t < GONE]
        self.start_ids = tuple(p.id for p in self.guests)
        self.teams = self.lobby_teams(final=True)     # (RANDOM: drawn now)
        self.party_game = self.party_on
        self.ff_game = self.ff_on
        self.field_seed = random.getrandbits(16)    # Capture Flag's rocks (build 224)
        self.field_size = self.field_now()          # NORMAL or DENSE (build 227)
        self.ring_dist = self.rings_pick if self.mode == CTF else int(RING_Z)   # RINGS (261)
        self.start_t = START_FOR
        self.start_gap = START_EVERY
        self._send_start()
        self.go = True
        return True

    def lobby_step(self, dt):
        """The lobby pages, each frame: say HELLO now and then, hear everyone."""
        self._age(dt)
        if self.notice_t > 0:
            self.notice_t -= dt
            if self.notice_t <= 0:
                self.notice = None
        self.hello_t -= dt
        if self.hello_t <= 0:
            self.hello_t = HELLO_EVERY
            self._say(self.role)
        self._hear()
        if self.role == HOST:
            self.guests = [p for p in self.guests if p.t < GONE]    # gone away: room again
        self._number_names()    # (who is about, and in which game, may have changed)

    def _age(self, dt):
        for p in self.players.values():
            p.t += dt

    def _ids(self):
        b = b""
        if self.role == HOST or (self.flying and self.hosting()):
            ids = self.start_ids if self.flying else tuple(p.id for p in self.guests)
            for i in ids[:MAX_PLAYERS]:
                b += bytes(i)
        return b + NO_ID * (MAX_PLAYERS - len(b) // 6)

    def _say(self, role, kind=HELLO):
        if role == JOIN or (role == FLYING and not self.hosting()):
            target = self.host_p.id if self.host_p is not None else NO_ID
        elif role == FLYING:
            target = self.link.id
        else:
            target = NO_ID
        hosting = role == HOST or (role == FLYING and self.hosting())
        if role == JOIN and self.rejoining:
            role = REJOIN           # (build 265: let us back in)
        if role == HOST and self.is_server:
            role = SERVER           # (the lobby and START say so: its guests are slots 0-3)
        if hosting:
            teams = self.teams if (self.flying or kind == START_PKT) else self.lobby_teams()
        else:
            teams = (0, 1, 0, 1, 0)
        fs = self.field_size if (self.flying or kind == START_PKT) else (
            self.field_now() if hosting else 0)
        rs, rn = ring_code(self.ring_dist if (self.flying or kind == START_PKT) else (
            self.rings_pick if hosting and self.mode == CTF else RING_Z))
        struct.pack_into(FMT, self.hello, 0, netplay.MAGIC, kind, role, self.colour, self.mode,
                         target, _name_bytes(self.my_name), self._ids(), self.team_pref,
                         self.options(), bytes(teams[:MAX_SLOTS]),
                         self.lives & 0xFF, self.defend_colour & 0xFF, self.teamopt(),
                         self.rounds & 0xFF, self.laser & 0xFF,
                         self.copt() | ((rn & 7) << COPT_RING_SHIFT),
                         self.field_seed & 0xFFFF, (self.device & DEV_MASK) | (fs << FIELD_SHIFT)
                         | ((rs & 3) << RINGS_SHIFT) | (DEV_RING_HI if rn & 8 else 0),
                         self.ship_i & 0xFF, (self.laser_i & 3) | ((self.fit_i & 3) << 2),
                         self.host_ship & 0xFF, self.host_ship2 & 0xFF)
        self.link.send(self.hello)

    def _send_start(self):
        self._say(HOST, START_PKT)

    def _end(self, why):
        """The game is over for us (ace sees .ended and goes back to the lobby)."""
        if self.ended is None:
            self.ended = why

    def _hear(self):
        """Read every packet waiting."""
        size = struct.calcsize(FMT)
        me = self.link.id
        while True:
            host, msg = self.link.recv()
            if msg is None:
                return
            if len(msg) < 4 or bytes(msg[0:2]) != netplay.MAGIC:
                continue
            if host == me:
                continue        # our own (a UDP broadcast comes back)
            kind = msg[2]
            if kind == netplay.POSE:
                self._hear_pose(host, msg)
                continue
            if kind >= HIT_PKT:
                self._hear_game(host, kind, msg)
                continue
            if (kind != HELLO and kind != START_PKT and kind != END_PKT) or len(msg) < size:
                continue
            (_, _, role, colour, mode, target, name, ids, pref, opts,
             teams, opts2, dcol, topt, rounds, laser, copt, fseed, dev, ship,
             hlaser, hship, hship2) = struct.unpack_from(FMT, msg, 0)
            hfit = (hlaser >> 2) & 3
            hlaser &= 3
            if hship > len(NET_SHIPS):
                hship = 0
            if hship2 > len(NET_SHIPS):
                hship2 = 0
            hid = bytes(host)
            back = role == REJOIN       # (build 265: a JOIN asking to be let back in)
            if back:
                role = JOIN
            p = self.players.get(hid)
            if p is None:
                p = Player(hid)     # a copy: the radio reuses its buffer
                self.players[hid] = p
            p.t = 0.0
            nm = name.decode().strip() or "?"
            if nm != p.base:    # a new player or a new name (numbered in lobby_step)
                p.base = p.name = nm
            p.colour = colour
            p.laser = laser
            p.device = dev & DEV_MASK
            p.ship_i = ship if ship < len(NET_SHIPS) else 0
            if kind == END_PKT:
                if self.flying and self.by_id.get(hid) is p:
                    self._drop(p, "LEFT")   # leaving: they are out of our game
                continue
            guests = tuple(bytes(ids[i:i + 6]) for i in range(0, 6 * MAX_PLAYERS, 6)
                           if bytes(ids[i:i + 6]) != NO_ID)
            if kind == START_PKT:
                if (self.role == JOIN and self.host_p is p and me in guests and not self.flying):
                    self.go = True          # our host started: fly
                    self.served = bool(role == SERVER or topt & SERVED)
                    self.mode = mode
                    self.start_ids = guests
                    self.teams = [t & 1 for t in bytes(teams)]   # (at the start, all known)
                    self._take_options(opts)
                    self.lives = opts2
                    self.rounds = rounds
                    self.defend_colour = dcol & 1
                    self._take_teamopt(topt)
                    self._take_copt(copt)
                    self.field_seed = fseed
                    self.field_size = (dev >> FIELD_SHIFT) & 3
                    self.ring_dist = ring_from((dev >> RINGS_SHIFT) & 3,       # (builds 261-262)
                                               ((copt >> COPT_RING_SHIFT) & 7) | (8 if dev & DEV_RING_HI else 0))
                    self.laser_i = hlaser if hlaser < len(LASER_KINDS) else 0
                    self.fit_i = hfit
                    self.host_ship = hship
                    self.host_ship2 = hship2
                continue
            p.role = role
            p.mode = mode
            p.team_pref = pref
            if role == HOST or role == FLYING or role == SERVER:
                p.teams = tuple(t if t <= UNKNOWN else 0 for t in bytes(teams))
                p.opts = opts
                p.opts2 = opts2
                p.rounds = rounds
                p.defend_colour = dcol & 1
                p.teamopt = topt
                p.copt = copt           # (build 239: STARTS: 3D on a guest's page)
                p.laser_i = hlaser if hlaser < len(LASER_KINDS) else 0
                p.fit_i = hfit
                p.host_ship = hship
                p.host_ship2 = hship2
                p.field = (dev >> FIELD_SHIFT) & 3
            p.target = bytes(target)
            p.guests = guests if role == HOST or role == FLYING or role == SERVER else ()
            if self.role == HOST and not self.flying:
                if role == JOIN and p.target == me:
                    if p not in self.guests and len(self.guests) < self.most_players() - self.seat():
                        self.guests.append(p)       # a guest (the first three to ask; a server four)
                elif p in self.guests:
                    self.guests.remove(p)           # gone back to the lobby, or elsewhere
            elif self.flying and self.by_id.get(hid) is p and role != FLYING:
                hid0 = me if self.hosting() or self.host_p is None else self.host_p.id
                # a HELLO from before START (hosting, or joining our host) isn't leaving
                if not (((role == HOST or role == SERVER) and p.slot == self.hslot)
                        or (role == JOIN and p.target == hid0)):
                    self._drop(p, "LEFT")           # back in the lobby: their END was lost
            if self.flying and self.is_server and self.hosting():   # the waiting room (265)
                if role == JOIN and p.target == me and self.by_id.get(hid) is not p:
                    if back and self._may_return(p):
                        if p in self.waiting:
                            self.waiting.remove(p)
                        self._readmit(p)
                        self.start_t = START_FOR    # START again, to them (the others,
                        self.start_gap = 0.0        # flying, take no notice)
                    elif p not in self.waiting:
                        self.waiting.append(p)
                elif p in self.waiting:
                    self.waiting.remove(p)          # gave up waiting
            elif (self.flying and role == FLYING and self.by_id.get(hid) is not p
                  and p.target == (me if self.hosting() or self.host_p is None else self.host_p.id)
                  and self._may_return(p)):
                self._readmit(p)                    # let back in by the server: flying again

    def _may_return(self, p):
        """p left our game part-way; may it come back (build 265)? Only to its old place,
        and not if it is out of the match (disqualified, or no lives)."""
        if p.id not in self.start_ids:
            return False
        slot = list(self.start_ids).index(p.id) + 1
        return slot not in self.roster and not self._is_out(slot)

    def _readmit(self, p):
        """p back in our game at its old place (build 265), as start() set it up."""
        slot = list(self.start_ids).index(p.id) + 1
        p.slot = slot
        self.roster[slot] = p
        self.by_id[p.id] = p
        p.ship = None
        p.pose = None
        p.fresh = False
        p.flag_label = None
        p.last_seq = None
        p.lost = False
        p.flags = 0
        if self.g is not None:
            self.g.say(p.name + " REJOINED", 2.0)

    def _drop(self, p, word):
        """Player p has left our game (word: LEFT or LOST)."""
        if self.by_id.get(p.id) is not p:
            return
        g = self.g
        if p.slot == self.hslot:        # the host: the game ends for everyone (Brian)
            if self._game_over():
                self._end(self.final_text())
            elif self.served:           # the server ended it (or was lost)
                self._end("SERVER ENDED THE GAME" if word == "LEFT" else "SERVER LOST")
            else:
                self._end("HOST " + word)
            return
        del self.by_id[p.id]
        self.roster.pop(p.slot, None)
        self._remove_ship(p)
        if self.hosting():
            for k in (0, 1):
                if self.carrier[k] == p.slot:   # its flag goes home
                    self.carrier[k] = NOBODY
                    self.state_t = 0.0
        if not self.roster and not COOPED[self.mode]:
            self._end(p.name + " " + word)      # nobody left to play
        elif g is not None:
            g.say(p.name + " " + word, 2.0)

    def _remove_ship(self, p):
        s = p.ship
        if s is not None:
            s.dead = True
            g = self.g
            if g is not None and s in g.objs:
                g.objs.remove(s)
        p.ship = None

    def _hear_game(self, host, kind, msg):
        """Combat and the host's word, from players in our game only."""
        g = self.g
        p = self.by_id.get(bytes(host)) if self.flying else None
        if p is None or g is None:
            return              # not someone in our game, or not flying
        p.t = 0.0
        if kind == HIT_PKT and len(msg) >= struct.calcsize(HIT_FMT):
            _, _, to, src, d = struct.unpack_from(HIT_FMT, msg, 0)
            if to == self.slot and not g.over and not self.frozen():   # (held: no harm)
                g._hurt(d / 16.0)
                self.last_by = p.slot if src != NPC_SRC else NPC_SRC
                self.last_by_t = 0.0
        elif kind == MISSILE_PKT and len(msg) >= struct.calcsize(MISSILE_FMT):
            self._hear_missile(p, msg)
        elif kind == NEXT_PKT and len(msg) >= struct.calcsize(NEXT_FMT):
            n = struct.unpack_from(NEXT_FMT, msg, 0)[3]
            if n > self.round:          # they pressed C: both back to the start
                self.round = n
                g.reset()
                self.start(g)
                g.say("ROUND %d" % n, 2.0)
        elif kind == GONE_PKT and len(msg) >= struct.calcsize(GONE_FMT):
            _, _, n, why, whose = struct.unpack_from(GONE_FMT, msg, 0)
            wm = self.watched.pop((whose, n), None)     # a copy we watched: gone too
            if wm is not None and not wm.dead:
                wm.dead = True
                g._boom(wm.x, wm.y, wm.z, 8)
            if whose != self.slot:
                return
            gm = self.ghosts.pop(n, None)
            if gm is not None and not gm.dead:
                gm.dead = True
                g._boom(gm.x, gm.y, gm.z, 8)
                if why == GONE_ECM:
                    g.say("ECM")
                    g.sfx("ecm")
        elif kind == KILLED_PKT and len(msg) >= struct.calcsize(KILLED_FMT):
            _, _, by, no = struct.unpack_from(KILLED_FMT, msg, 0)
            key = (p.slot, no)
            if key in self.seen_kills:
                return
            self.seen_kills.append(key)
            if len(self.seen_kills) > 16:
                self.seen_kills.pop(0)
            self._killed(p.slot, by)
        elif kind == STATE_PKT and p.slot == self.hslot and len(msg) >= struct.calcsize(STATE_FMT):
            v = struct.unpack_from(STATE_FMT, msg, 0)
            n = MAX_SLOTS
            self._set_state(v[2], v[3], v[4] / 10.0, v[5:5 + n], v[5 + n:7 + n], v[7 + n:9 + n],
                            v[9 + n], v[10 + n], v[11 + n], v[12 + n:12 + 2 * n], v[12 + 2 * n])
        elif (kind == RESULTS_PKT and p.slot == self.hslot and self.served
              and len(msg) >= struct.calcsize(RESULTS_FMT)):
            v = struct.unpack_from(RESULTS_FMT, msg, 0)
            if v[2] == self.slot:       # ours (each player's own packet)
                self.results = v[3:8]
        elif kind == NPCS_PKT and p.slot == self.hslot:
            self._hear_npcs(msg)
        elif self.hosting() and kind == NPC_HIT_PKT and len(msg) >= struct.calcsize(NPC_HIT_FMT):
            _, _, n, d = struct.unpack_from(NPC_HIT_FMT, msg, 0)
            self._npc_hurt(n, d / 16.0, p.slot)
        elif self.hosting() and kind == CLAIM_PKT and len(msg) >= struct.calcsize(CLAIM_FMT):
            _, _, what, ring, no = struct.unpack_from(CLAIM_FMT, msg, 0)
            key = (p.slot, no)
            if key not in self.seen_claims:
                self.seen_claims.append(key)
                if len(self.seen_claims) > 16:
                    self.seen_claims.pop(0)
                self._claim(p.slot, what, ring)

    def _hear_missile(self, p, msg):
        g = self.g
        _, _, n, to, x, y, z, nx, ny, nz = struct.unpack_from(MISSILE_FMT, msg, 0)
        key = (p.slot, n)
        if key in self.seen_missiles or g.missile_bp is None:
            return              # a repeat
        if to & NPC_BIT:
            if not self.hosting():      # at one of the host's ships: the host flies it; we
                if not g.over:          # see a copy
                    self._watch_missile(key, self.convoy if (to & 0x7F) == 0
                                        else self.npcs.get(to & 0x7F), msg)
                return
            t = self.convoy if (to & 0x7F) == 0 else self.npcs.get(to & 0x7F)
            if t is None or t.dead:
                return
        elif to != self.slot or g.over:
            if to != self.slot and not g.over:      # at someone else: we see a copy
                tp = self.roster.get(to)
                self._watch_missile(key, tp.ship if tp is not None else None, msg)
            return
        else:
            t = None
        self.seen_missiles.append(key)
        if len(self.seen_missiles) > 16:
            self.seen_missiles.pop(0)
        k = 1.0 / 16384
        m = [0.0] * 9
        game._look(m, *game._unit(nx * k, ny * k, nz * k))
        if t is not None:       # the host flies a guest's missile at its own ship
            mo = game.Obj(g.missile_bp, "pmissile", 0.0, 0.0, 0.0)
            g.place(mo, x * 0.25, y * 0.25, z * 0.25, m)
            mo.target = t
            mo.t = 8.0
            mo.net_id = n
            t.net_killer = p.slot
            g.objs.append(mo)
            self.npc_missiles[key] = mo
            return
        mo = game.Obj(g.missile_bp, "missile", 0.0, 0.0, 0.0)
        g.place(mo, x * 0.25, y * 0.25, z * 0.25, m)
        mo.t = 12.0
        mo.net_id = n
        g.objs.append(mo)
        self.incoming[key] = mo
        g.say("INCOMING MISSILE")
        g.sfx("incoming")

    def _watch_missile(self, key, t, msg):
        """A copy of another player's missile at t (another player's ship, or the host's),
        only to be seen (Brian, 2026-12-09): it homes on t as the game's own ghosts do
        (Obj.ghost: harmless) and goes when t's game says GONE."""
        g = self.g
        if t is None or t.dead or key in self.watched:
            return
        self.seen_missiles.append(key)
        if len(self.seen_missiles) > 16:
            self.seen_missiles.pop(0)
        _, _, n, to, x, y, z, nx, ny, nz = struct.unpack_from(MISSILE_FMT, msg, 0)
        k = 1.0 / 16384
        m = [0.0] * 9
        game._look(m, *game._unit(nx * k, ny * k, nz * k))
        mo = game.Obj(g.missile_bp, "pmissile", 0.0, 0.0, 0.0)
        g.place(mo, x * 0.25, y * 0.25, z * 0.25, m)
        mo.target = t
        mo.t = 8.0
        mo.ghost = True
        mo.silent = True                # (others' hits make no sound: Brian, 2026-12-09)
        mo.net_id = n
        g.objs.append(mo)
        self.watched[key] = mo

    # called by the Game (g.net) ------------------------------------------------------

    def laser_hit(self, o, damage):
        """Our laser hit another player's ship o: they take the damage."""
        d = int(damage * 16)
        struct.pack_into(HIT_FMT, self.pkt, 0, netplay.MAGIC, HIT_PKT, o.net_slot, self.slot,
                         0 if d < 0 else (65535 if d > 65535 else d))
        self.link.send(memoryview(self.pkt)[:struct.calcsize(HIT_FMT)])

    def npc_laser(self, o, damage):
        """Our laser hit one of the host's ships (kind "npc"): the host's game takes it."""
        d = int(damage * 16)
        struct.pack_into(NPC_HIT_FMT, self.pkt, 0, netplay.MAGIC, NPC_HIT_PKT, o.net_id,
                         0 if d < 0 else (65535 if d > 65535 else d))
        self.link.send(memoryview(self.pkt)[:struct.calcsize(NPC_HIT_FMT)])

    def npc_hits(self, o, damage):
        """The host's pirate hit another player's ship o (host only)."""
        d = int(damage * 16)
        struct.pack_into(HIT_FMT, self.pkt, 0, netplay.MAGIC, HIT_PKT, o.net_slot, NPC_SRC,
                         0 if d < 0 else (65535 if d > 65535 else d))
        self.link.send(memoryview(self.pkt)[:struct.calcsize(HIT_FMT)])

    def missile_fired(self, o, t):
        """We launched missile o at t (another player's ship, or one of the host's):
        their game flies it (o is a harmless copy)."""
        g = self.g
        if g is None or g.anchor is None:
            return
        self.missile_n = self.missile_n % 255 + 1
        n = o.net_id = self.missile_n
        self.ghosts[n] = o
        to = t.net_slot if t.kind == "player" else (NPC_BIT | t.net_id)
        x, y, z = g.world_point(o.x, o.y, o.z)
        m = g.world_pose()[3]
        struct.pack_into(MISSILE_FMT, self.pkt, 0, netplay.MAGIC, MISSILE_PKT, n, to,
                         int(x * 4), int(y * 4), int(z * 4),
                         netplay._s(m[6]), netplay._s(m[7]), netplay._s(m[8]))
        for _ in range(AGAIN):
            self.link.send(self.pkt)

    def prey_for(self, o):
        """The host's pirate o picks whom to go after: an Obj (the convoy, or another
        player's ship), or None for the host. Kept until it is gone (o.net_prey)."""
        t = self._prey(o.net_prey)
        if t is not False:
            return t
        g = self.g
        choice = []
        if self.convoy is not None and not self.convoy.dead and self.result == 0:
            choice += ["c", "c"]
        if g is not None and not g.over and not self.is_server and self.team_of(self.slot) == 0:
            choice.append(self.hslot)   # the host itself (a server has no ship)
        for s, p in self.roster.items():
            if p.ship is not None and not (RAIDED[self.mode] and self.team_of(s) == 1):
                choice.append(s)
        if not choice:
            o.net_prey = 0
            return None
        o.net_prey = random.choice(choice)
        t = self._prey(o.net_prey)
        return None if t is False else t

    def _prey(self, w):
        """What w (o.net_prey) means now: an Obj, None (the host), or False if it is gone."""
        if w is None:
            return False
        if w == "c":
            c = self.convoy
            return c if c is not None and not c.dead and self.result == 0 else False
        if w == self.hslot and not self.is_server:
            g = self.g
            return None if g is not None and not g.over else False
        p = self.roster.get(w)
        return p.ship if p is not None and p.ship is not None and not p.ship.dead else False

    def _gone(self, n, why, whose):
        struct.pack_into(GONE_FMT, self.pkt, 0, netplay.MAGIC, GONE_PKT, n, why, whose)
        for _ in range(AGAIN):
            self.link.send(memoryview(self.pkt)[:struct.calcsize(GONE_FMT)])

    def _hear_pose(self, host, msg):
        p = self.by_id.get(bytes(host)) if self.flying else None
        if p is None:
            return              # not someone in our game
        p.t = 0.0
        r = netplay.read_pose_i(msg, p.pose_m)
        if r is None:
            return
        seq = r[1]
        if p.last_seq is not None and not netplay.newer(seq, p.last_seq):
            return              # late (its axes were read over ours: the next pose puts them right)
        p.last_seq = seq
        p.pose = (r[2], r[3], r[4], r[5])
        p.flags = r[6]
        p.fresh = True

    # ---- the host's ships, as the others see them -----------------------------------------

    def _hear_npcs(self, msg):
        g = self.g
        hs = struct.calcsize(NPCS_HEAD)
        if len(msg) < hs:
            return
        n = msg[3]
        if len(msg) < hs + n * NPC_SIZE:
            return
        for i in range(n):
            v = struct.unpack_from(NPC_FMT, msg, hs + i * NPC_SIZE)
            ident, typ, flags, speed = v[0], v[1], v[2], v[3]
            o = self.npcs.get(ident)
            if flags & (netplay.DEAD | DOCKED):
                if o is not None:
                    del self.npcs[ident]
                    self.npc_seen.pop(ident, None)
                    if o in g.objs:
                        g.objs.remove(o)
                        if not flags & DOCKED:      # docked: just gone (STATE says so)
                            g._boom(o.x, o.y, o.z, 8 + 2 * min(o.bp.explosions, 6))
                            g.sfx("explode")
                    o.dead = True
                continue
            if o is None:
                name = game.PIRATES[typ] if typ < len(game.PIRATES) else None
                bp = g.types.get(name) if name else None
                if bp is None:
                    bp = next((b for b in g.types.values() if b.energy and b.name != "MISSILE"), None)
                if bp is None:
                    continue
                o = game.Obj(bp, "npc", 0.0, 0.0, 0.0)
                o.net_id = ident
                o.pose_m = [0] * 9      # axes x 16384
                o.pose = (0, 0, 0)
                o.fresh = False
                o.firing = 0
                o.friend = RAIDED[self.mode] and self.team_of(self.slot) == 1   # a raider's pirates
                self.npcs[ident] = o
                g.objs.append(o)
            elif o not in g.objs:
                g.objs.append(o)
            m = o.pose_m        # whole numbers (build 163)
            m[6], m[7], m[8] = v[7], v[8], v[9]
            m[3], m[4], m[5] = v[10], v[11], v[12]
            m[0] = (m[4] * m[8] - m[5] * m[7]) >> 14
            m[1] = (m[5] * m[6] - m[3] * m[8]) >> 14
            m[2] = (m[3] * m[7] - m[4] * m[6]) >> 14
            o.pose = (v[4] * 8, v[5] * 8, v[6] * 8)
            o.speed = speed
            o.fresh = True
            o.firing = flags & netplay.FIRING
            self.npc_seen[ident] = 0.0

    def _show_npcs(self, g, dt):
        """The host's ships: placed when a pose comes (whole numbers, Game.place_i), moved
        by the game between; gone if not heard of for NPC_GONE."""
        gone = None
        seen = self.npc_seen
        for ident in seen:
            t = seen[ident] + dt
            seen[ident] = t
            o = self.npcs.get(ident)
            if o is None:
                continue
            if t > NPC_GONE:            # heard of no more: gone without a word
                if gone is None:
                    gone = []
                gone.append(ident)
                continue
            if o.fresh:
                o.fresh = False
                x, y, z = o.pose
                g.place_i(o, x, y, z, o.pose_m)
            if o.firing:
                self._beam_at_me(o)
        if gone is not None:
            for ident in gone:
                del seen[ident]
                o = self.npcs.pop(ident)
                o.dead = True
                if o in g.objs:
                    g.objs.remove(o)

    def _beam_at_me(self, s, view=0, player=False):
        """Their laser drawn at us if the way it fires (their view: build 243) points at us;
        a player's at anyone else is drawn going that way (s.beam_far: cockpit._far_beam;
        Brian, 2026-12-08: "yes" to showing other players' lasers)."""
        d = (s.x * s.x + s.y * s.y + s.z * s.z) ** 0.5
        vx, vy, vz = netplay.view_dir(s.m, view)    # (its axes as we see them)
        if d > 1 and -(s.x * vx + s.y * vy + s.z * vz) / d > BEAM_CONE:
            s.beam = 0.1
        elif player:
            s.beam_far = 0.1
            s.beam_way = (vx, vy, vz)
            s.beam_view = view

    def _npc_hurt(self, n, damage, slot):
        """Host: a guest's laser hit our ship n (0: the convoy)."""
        g = self.g
        o = self.convoy if n == 0 else self.npcs.get(n)
        if o is None or o.dead:
            return
        o.energy -= damage
        o.hit = 0.12
        o.net_killer = slot
        if n:
            o.net_prey = slot           # it turns on whoever shot it
            o.prey = None
            if o.state == "trade" or o.state == "patrol":
                o.state = "attack"
        if o.energy <= 0:
            o.dead = True
            g._boom(o.x, o.y, o.z, 8 + 2 * min(o.bp.explosions, 6))
            g.sfx("explode")

    def _spawn_pirates(self, g):
        """Host: a wave of pirates. The station modes: from all round the station, every other
        one making to dock with it. The convoy modes (build 223, Brian): the first wave one a
        player, each after one more, up to PIRATES MAX; the first half from ahead of the
        convoy, the rest FLANK_DELAY later from anywhere round it."""
        alive = len(self.npcs)
        station = STATIONED[self.mode]
        if self.mode == COOP:
            players = len(self.roster) + (0 if self.is_server else 1)
            n = min(players + self.wave_n, self.pirates_max())
        elif self.mode == SCOOP:
            n = 1 + len(self.roster)
        else:           # a raid: the pirates help the raiders, only while they are fewer
            if not self.pirates:
                return
            d, r = self._counts()
            n = max(0, 1 + d - r)
            if not station:
                n = min(n, self.pirates_max())
        if station and self.growing and n > 0:
            n += int(self.mtime / GROW_EVERY)   # one more a wave each minute
        n = min(n, MAX_NPCS - alive)
        self.wave_n += 1
        if n <= 0:
            return
        if station:
            for i in range(n):  # from anywhere round it
                self._add_pirate(g, _round_way, 0.0, i % 2 == 0)
        else:
            lead = (n + 1) // 2
            for _ in range(lead):   # ahead of the convoy, within LEAD_CONE of its path
                self._add_pirate(g, _ahead_way, convoy_z(self.mtime, self.guard_time()), False)
            self.flank_n = n - lead
            self.flank_t = FLANK_DELAY
        g.say("PIRATES INBOUND", 2.0)

    def _flankers(self, g):
        """Host, convoy modes: the rest of the wave, from round about (build 223)."""
        n = min(self.flank_n, MAX_NPCS - len(self.npcs))
        self.flank_n = 0
        cz = convoy_z(self.mtime, self.guard_time())
        for _ in range(n):
            self._add_pirate(g, _flank_way, cz, False)

    def _add_pirate(self, g, way, cz, docker):
        """Host: one pirate, 5000-7000 out from (0, 0, cz) along way() (a unit vector; drawn
        after its type, as before build 223), facing in."""
        names = [s for s in game.PIRATES if s in g.types]
        if not names:
            return
        name = game.PIRATES[random.randint(0, 255) & random.randint(0, 255) & 7]
        if name not in g.types:
            name = random.choice(names)
        bp = g.types[name]
        dx, dy, dz = way()
        d = game._rnd(5000, 7000)
        x, y, z = dx * d, dy * d, cz + dz * d
        o = game.Obj(bp, "ship", 0.0, 0.0, 0.0)
        g.place(o, x, y, z, _pose(0, 0, 0, -dx, -dy, -dz)[3])
        o.role = "pirate"
        o.state = "attack"
        if docker:          # means to dock: attacks the station till its shield
            o.net_docker = True     # is down, then docks (_shield_step, Duel.dock_target)
            o.dest = "station"
            o.net_prey = "c"
        o.speed = bp.speed * 0.5
        o.leveled = True            # as the game does for its own (Game.step)
        o.energy *= g.energy_k
        o.max_energy = o.energy
        self.npc_n = self.npc_n % 120 + 1
        while self.npc_n in self.npcs:
            self.npc_n = self.npc_n % 120 + 1
        o.net_id = self.npc_n
        o.net_type = game.PIRATES.index(name)
        self.npcs[o.net_id] = o
        g.objs.append(o)

    def _solid_convoy(self, g, c):
        """Host: a pirate inside the convoy's box (and its own size) is put out the nearest
        way, hurt as a player is by a bump (never destroyed by it) and breaks away (build 223, Brian: "the
        convoy ship should be solid and pirates unable to fly through")."""
        b = c.box
        m = c.m
        for o in self.npcs.values():
            if o.dead or o.kind != "ship":
                continue
            rx, ry, rz = o.x - c.x, o.y - c.y, o.z - c.z
            pr = o.bp.crash_r
            r = b[6] + pr
            if abs(rx) > r or abs(ry) > r or abs(rz) > r:
                continue
            best = None
            for i in range(3):
                v = rx * m[3 * i] + ry * m[3 * i + 1] + rz * m[3 * i + 2]
                lo, hi = b[2 * i] - pr, b[2 * i + 1] + pr
                if v <= lo or v >= hi:
                    best = None
                    break
                out = lo - v - 60.0 if v - lo < hi - v else hi - v + 60.0
                if best is None or abs(out) < abs(best[0]):
                    best = (out, i)
            if best is None:
                continue
            k, i = best
            o.x += m[3 * i] * k
            o.y += m[3 * i + 1] * k
            o.z += m[3 * i + 2] * k
            if o.ram_t <= 0:
                o.ram_t = game.RAM_AGAIN
                o.energy = max(1.0, o.energy - 10.0 - o.speed * 0.5)  # (as a player's bump)
                sg = 1.0 if k > 0 else -1.0     # breaks away from it, for a moment
                o.state = "break"
                o.t = game._rnd(1.2, 2.4)
                o.aim = list(game._unit(m[3 * i] * sg + game._rnd(-0.3, 0.3),
                                        m[3 * i + 1] * sg + game._rnd(-0.3, 0.3),
                                        m[3 * i + 2] * sg + game._rnd(-0.3, 0.3)))

    def _send_npcs(self, g):
        """Host: our ships' poses (and those just destroyed, to explode) to the others."""
        k = 0
        hs = NPCS_HEAD_SIZE
        buf = self.npc_buf
        c = g.anchor_ints()     # whole numbers (build 163; the axes too since 169)
        ax, ay, az, w, p = c[2], c[3], c[4], c[5], c[6]
        for ident, o in self.npcs.items():
            if k >= NPC_SLOTS:
                break
            x, y, z = int(o.x) - ax, int(o.y) - ay, int(o.z) - az
            om = game._axes_i(o)    # its axes x 16384 (build 169: not o.m's floats)
            n0, n1, n2 = om[6], om[7], om[8]
            r0, r1, r2 = om[3], om[4], om[5]
            flags = netplay.FIRING if (o.beam > 0 or o.shot > 0) else 0
            sp = int(o.speed)
            struct.pack_into(NPC_FMT, buf, hs + k * NPC_SIZE, ident, o.net_type, flags,
                             sp if sp < 255 else 255,
                             _c16((x * p[0] + y * p[1] + z * p[2]) >> 15),     # world, / 8
                             _c16((x * p[3] + y * p[4] + z * p[5]) >> 15),
                             _c16((x * p[6] + y * p[7] + z * p[8]) >> 15),
                             _c16((n0 * w[0] + n1 * w[1] + n2 * w[2]) >> 14),
                             _c16((n0 * w[3] + n1 * w[4] + n2 * w[5]) >> 14),
                             _c16((n0 * w[6] + n1 * w[7] + n2 * w[8]) >> 14),
                             _c16((r0 * w[0] + r1 * w[1] + r2 * w[2]) >> 14),
                             _c16((r0 * w[3] + r1 * w[4] + r2 * w[5]) >> 14),
                             _c16((r0 * w[6] + r1 * w[7] + r2 * w[8]) >> 14))
            k += 1
        for d in self.npc_dead:
            if k >= NPC_SLOTS:
                break
            struct.pack_into(NPC_FMT, buf, hs + k * NPC_SIZE, d[0], d[1], d[3],
                             0, 0, 0, 0, 0, 0, 16384, 0, 16384, 0)
            k += 1
        if k == 0:
            return
        struct.pack_into(NPCS_HEAD, buf, 0, netplay.MAGIC, NPCS_PKT, k)
        self.link.send(memoryview(buf)[:hs + k * NPC_SIZE])

    @staticmethod
    def _world_axis(a, m, i):
        """Row i of an object's axes (m, ours) in the shared world's coordinates."""
        w = a.m
        p, q, r = m[i], m[i + 1], m[i + 2]
        return (p * w[0] + q * w[1] + r * w[2], p * w[3] + q * w[4] + r * w[5],
                p * w[6] + q * w[7] + r * w[8])

    # ---- the score, the flags and the convoy (the host decides) ----------------------

    def _name(self, slot):
        if slot == self.slot:
            return self.name
        p = self.roster.get(slot)
        return p.name if p is not None else "?"

    def _is_out(self, slot):
        """Out till the next match: no lives left, or left the playing field."""
        return (bool(self.lives) and slot in self.out) or slot in self.dq

    def _killed(self, victim, by):
        """Someone (victim, a slot) was destroyed by `by`: the host scores it; all say it."""
        g = self.g
        if self.result == 0:
            self._tally_kill(victim, by)
        if by == DQ_SRC and victim < MAX_SLOTS:
            self.dq.add(victim)         # left the playing field: out till the next match
        if self.lives and victim < MAX_SLOTS:
            self.lives_lost[victim] += 1
            if self.lives_lost[victim] >= self.lives:
                self.out.add(victim)    # no lives left: out till the next match
        if self.hosting() and self.result == 0:
            scores, team, carrier = list(self.scores), list(self.team), list(self.carrier)
            if by < MAX_SLOTS and by != victim:
                if self.mode == FFA or self.mode == DUEL:
                    scores[by] += 1
                elif self.mode == TEAMS and self.team_of(by) != self.team_of(victim):
                    scores[by] += 1
                    team[self.team_of(by)] += 1
            for k in (0, 1):
                if carrier[k] == victim:
                    carrier[k] = NOBODY     # its flag goes home
            self._set_state(self.match, self._winner(scores, team), self.mtime, scores, team,
                            carrier, self.hp)
        if g is not None:
            if victim == self.slot:
                return
            if by == self.slot:
                g.say("YOU DESTROYED " + self._name(victim), 2.5)
            elif by < MAX_SLOTS:
                g.say("%s DESTROYED BY %s" % (self._name(victim), self._name(by)), 2.5)
            elif by == DQ_SRC:
                g.say(self._name(victim) + " LEFT THE FIELD", 2.5)
            else:
                g.say(self._name(victim) + " DESTROYED", 2.5)

    def _winner(self, scores, team):
        if self.result:
            return self.result
        if self.mode == FFA or self.mode == DUEL:
            for s in range(MAX_SLOTS):
                if scores[s] >= self.win_kills():
                    return 10 + s
        elif self.mode == TEAMS or self.mode == CTF:
            win = TEAM_WIN if self.mode == TEAMS else CTF_WIN
            for k in (0, 1):
                if team[k] >= win:
                    return 1 + k
        return 0

    def _claim(self, slot, what, ring):
        """Host: slot flew through ring (a team's): taking that flag, or bringing one home;
        or DOCK: a raider docked with the station."""
        if what == DOCK:
            c = self.convoy
            if (self.mode == SRAID and not self.result and self.team_of(slot) == 1
                    and c is not None and not c.dead and self.shield <= DOCK_LATE):
                self.docked += 1        # (over DOCK_LIMIT: _host_step ends the round)
                self.hud_cache = None
                self.state_t = 0.0
                if self.g is not None:
                    self.g.say(self._dock_say(), 2.5)
            return
        if self.mode != CTF or self.result:
            return
        t = self.team_of(slot)
        scores, team, carrier = list(self.scores), list(self.team), list(self.carrier)
        if what == TAKE and ring != t and carrier[ring] == NOBODY and carrier[t] != slot:
            carrier[ring] = slot
        elif what == CAPTURE and ring == t and carrier[1 - t] == slot:
            carrier[1 - t] = NOBODY
            scores[slot] += 1
            team[t] += 1
        else:
            return
        self._set_state(self.match, self._winner(scores, team), self.mtime, scores, team,
                        carrier, self.hp)

    def _slots(self):
        """Every player's slot in the game now, us included (a server has none)."""
        return ([] if self.is_server else [self.slot]) + list(self.roster)

    def _end_result(self):
        """Host: the match's result from LIVES (the last one or team left) or TIME (the
        most kills or flags); 0 while it goes on. The guarded modes' own in _host_step."""
        m = self.mode
        slots = self._slots()
        timed = self.time_limit() and self.mtime >= self.time_limit()
        if TEAMED[m]:
            if (self.lives or self.dq) and len(slots) > 1:
                out0, out1 = self._side_out(0), self._side_out(1)
                if out0 or out1:
                    return DRAW if out0 and out1 else (2 if out0 else 1)
            if timed:
                t0, t1 = self.team
                return DRAW if t0 == t1 else (1 if t0 > t1 else 2)
            return 0
        if (self.lives or self.dq) and len(slots) > 1:
            left = [s for s in slots if not self._is_out(s)]
            if len(left) <= 1:
                return 10 + left[0] if left else DRAW
        if timed:
            best = max(self.scores[s] for s in slots)
            top = [s for s in slots if self.scores[s] == best]
            return 10 + top[0] if len(top) == 1 else DRAW
        return 0

    def _game_over(self):
        """The last match's result is in: the game ends (then the lobby)."""
        return self.final and self.result != 0

    def _win_keys(self):
        """Matches won are kept by slot (DUEL, FREE FOR ALL) or by team ([0], [1])."""
        return "slot" if self.mode == FFA or self.mode == DUEL else "team"

    def _game_tally(self):
        """A new game's own tally (build 217): our kills and deaths over every round, and which
        players destroyed us how often, for the nemesis."""
        self.game_kills = 0
        self.game_deaths = 0
        self.killed_by = {}     # slot -> times that player destroyed us this game
        self.last_killer = NOBODY
        self.results = None     # (the server's RESULTS come at the game's end: build 221)

    def _tally_kill(self, victim, by):
        """Our own counts: a kill when we destroyed another player (a team-mate isn't one), a
        death and who did it when it was us."""
        me = self.slot
        if victim == me:
            self.my_deaths += 1
            self.game_deaths += 1
            if by < MAX_SLOTS and by != me:     # (players only, not the pirates: build 218)
                self.killed_by[by] = self.killed_by.get(by, 0) + 1
                self.last_killer = by
        elif by == me and victim < MAX_SLOTS and not COOPED[self.mode] and not (
                TEAMED[self.mode] and self.team_of(victim) == self.team_of(me)):
            self.my_kills += 1
            self.game_kills += 1

    def nemesis(self):
        """Who destroyed us most this game: (name, times, rgb), or None. A tie: the one who
        did it last among them, else the first. Real players only, and only in the player
        against player modes (build 218, Brian): none in co-op."""
        kb = self.killed_by
        if not kb or COOPED[self.mode]:
            return None
        most = max(kb.values())
        top = [k for k in sorted(kb) if kb[k] == most]
        who = self.last_killer if self.last_killer in top else top[0]
        return self._name(who), most, self._rgb(who)

    def _tally_lines(self, ck, game=True):
        """Our own tallies under a round's result (build 217, Brian: "tallys for each rounds
        kills, deaths and overall tally for the match ... who the players nemesis is"): this
        round's, the game's so far when it has more than one round, and the nemesis."""
        coop = COOPED[self.mode]

        def kd(k, d):
            return ("PIRATES %d  DEATHS %d" if coop else "KILLS %d  DEATHS %d") % (k, d)
        several = self.rounds != 1
        out = ((("ROUND: " if several else "") + kd(self.my_kills, self.my_deaths), 12,
                ck.WHITE),)
        if several and game:
            out += (("GAME: " + kd(self.game_kills, self.game_deaths), 12, ck.WHITE),)
        n = self.nemesis()
        if n is not None:
            out += (("NEMESIS: %s (%d)" % (n[0], n[1]), 12, n[2]),)
        return out

    def send_results(self, rows):
        """A server, at the game's end (build 221): each player's results, one packet each,
        repeated for START_FOR. rows: (slot, kills, deaths, rating, score, awards mask)."""
        out = []
        for slot, kills, deaths, rating, score, mask in rows:
            out.append(struct.pack(RESULTS_FMT, netplay.MAGIC, RESULTS_PKT, slot & 0xFF,
                                   min(255, max(0, kills)), min(255, max(0, deaths)), rating & 0xFF,
                                   max(-32768, min(32767, score)), mask & 0xFFFFFFFF))
        self.results_out = out
        self.results_t = START_FOR
        self.results_gap = 0.0

    def _side(self, k):
        """(name, plural) of team k as the end screens say it (build 215): RED TEAM, BLUE
        TEAM; DEFENDERS and PIRATES (co-op) or RAIDERS (a raid)."""
        if GUARDED[self.mode] and not TEAMED[self.mode]:
            return ("DEFENDERS" if k == 0 else "PIRATES"), True
        if RAIDED[self.mode]:
            return ("DEFENDERS" if k == 0 else "RAIDERS"), True
        return TEAM_NAMES[k] + " TEAM", False

    def _who(self, slot):
        """(name, plural) of a player: YOU (which takes "win" as a plural does) or their name."""
        return ("YOU", True) if slot == self.slot else (self._name(slot), False)

    def _game_won(self):
        """The game's result after the last round: (who, plural, rounds) with who None for a
        draw; rounds the winner's rounds won (a draw: each top one's)."""
        w = self.wins
        if self._win_keys() == "slot":
            slots = sorted(self._slots())
            best = max(w[s] for s in slots) if slots else 0
            top = [s for s in slots if w[s] == best]
            if len(top) != 1:
                return None, False, best
            who, plural = self._who(top[0])
            return who, plural, best
        if w[0] == w[1]:
            return None, False, w[0]
        k = 0 if w[0] > w[1] else 1
        who, plural = self._side(k)
        return who, plural, w[k]

    def _rounds_line(self):
        """The game's rounds as said under its winner (build 215: "1-0-0-0" wasn't clear):
        "2 OF 3 ROUNDS", "2 ROUNDS TO 1" (two teams), "1 ROUND EACH" (a draw)."""
        who, _, n = self._game_won()
        if who is None:
            return "%d ROUND%s EACH" % (n, "" if n == 1 else "S")
        if self._win_keys() == "team":
            other = min(self.wins[0], self.wins[1])
            return "%d ROUND%s TO %d" % (n, "" if n == 1 else "S", other)
        return "%d OF %d ROUNDS" % (n, max(self.rounds, self.match + 1))

    def outcome(self):
        """The game (after its last round) for us: 1 won (us, or our team or side), 0 drawn,
        -1 lost (build 222: which tune)."""
        w = self.wins
        if self._win_keys() == "slot":
            slots = list(self._slots())
            best = max(w[s] for s in slots) if slots else 0
            top = [s for s in slots if w[s] == best]
            if len(top) != 1:
                return 0
            return 1 if top[0] == self.slot else -1
        if w[0] == w[1]:
            return 0
        return 1 if (0 if w[0] > w[1] else 1) == self.team_of(self.slot) else -1

    def final_text(self):
        """The game's result in one line, said afterwards (the lobby's notice, so "WON"):
        "ANN WON", "RED TEAM WON", "GAME DRAWN"; over more rounds with how many."""
        who, _, _ = self._game_won()
        head = "GAME DRAWN" if who is None else who + " WON"
        if self.rounds == 1:
            return head
        return head + ", " + self._rounds_line()

    def _dock_say(self):
        """A pirate, or a raider, docked: YOU, if it was us (held at our start since)."""
        return "%s DOCKED %d/%d" % ("YOU" if self.dock_t > 0 else "PIRATE", self.docked, DOCK_LIMIT)

    def _set_state(self, match, result, t, scores, team, carrier, hp, docked=None, shield=None,
                   wins=None, final=None):
        """The host's word (made here if we host, or heard in STATE): say what changed."""
        g = self.g
        if not self.hosting():
            if match < self.match and self.match - match < 128:
                return          # an old STATE
            if abs(t - self.mtime) > 0.3 or match != self.match:
                self.mtime = t
        else:
            self.state_t = 0.0  # tell everyone at once
        new_match = match != self.match
        if new_match:
            self.match = match
            self.result = 0
            self.result_t = 0.0
            if not self.hosting() and g is not None:
                self._new_match(g)
        say = None
        if not new_match:
            for k in (0, 1):
                was, now = self.carrier[k], carrier[k]
                if was == now:
                    continue
                flag = TEAM_NAMES[k] + " FLAG"
                if now != NOBODY:
                    say = "YOU HAVE THE " + flag if now == self.slot else (
                        self._name(now) + " HAS THE " + flag)
                elif team[1 - k] > self.team[1 - k]:
                    say = ("YOU" if was == self.slot else self._name(was)) + " CAPTURED THE " + flag
                else:
                    say = flag + " RETURNED"
            if hp == 0 and self.hp > 0 and self.convoy is not None:
                c = self.convoy
                if not c.dead and g is not None:
                    c.dead = True
                    if c in g.objs:
                        g.objs.remove(c)
                        g._boom(c.x, c.y, c.z, 20)
                        g.sfx("explode")
        if shield is not None and shield != self.shield_b:
            if not new_match:
                say = self._shield_say(self.shield_b, shield) or say
            self.shield_b = shield
        if docked is not None and docked != self.docked:
            more = docked > self.docked
            self.docked = docked
            if more and not new_match:
                say = self._dock_say()
        if self.hosting():          # the host keeps the game's score
            if result and not self.result and result != DRAW:
                k = result - 10 if result >= 10 else result - 1
                if 0 <= k < MAX_SLOTS:
                    self.wins[k] += 1
            self.final = bool(self.rounds) and self.match + 1 >= self.rounds
        else:
            if wins is not None:
                self.wins = list(wins)
            if final is not None:
                self.final = bool(final)
        if result and not self.result:
            self.result_t = FINAL_FOR if self.final else RESULT_FOR
            say = None          # the result's own screen says it
            if self.final and g is not None and not self.is_server:     # GAME OVER: a tune
                o = self.outcome()                                      # (build 222)
                g.sounds.append("win" if o > 0 else ("lose" if o < 0 else "draw"))  # (past sfx's
                # four a frame: the last kill's explosion comes in the same frame)
        self.result = result
        if COOPED[self.mode]:       # co-op: our kills are the pirates the host scored us (279)
            n = scores[self.slot] - (0 if new_match else self.scores[self.slot])
            if n > 0:
                self.my_kills += n
                self.game_kills += n
        self.scores = list(scores)
        self.team = list(team)
        self.carrier = list(carrier)
        self.hp = hp
        self.hud_cache = None
        if self.rings[0] is not None:
            for k in (0, 1):        # a ring goes grey while its flag is away
                self.rings[k].rgb = TEAM_RGB[k] if carrier[k] == NOBODY else TAKEN_RGB
        if say and g is not None:
            g.say(say, 2.5)

    def _send_state(self):
        struct.pack_into(STATE_FMT, self.state_buf, 0, netplay.MAGIC, STATE_PKT,
                         self.match & 0xFF, self.result, min(65535, int(self.mtime * 10)),
                         *(self.scores[:MAX_SLOTS] + [self.team[0], self.team[1],
                                                      self.carrier[0], self.carrier[1], self.hp,
                                                      min(255, self.docked), self.shield_b]
                           + [min(255, w) for w in self.wins[:MAX_SLOTS]]
                           + [1 if self.final else 0]))
        self.link.send(self.state_buf)

    def _new_match(self, g):
        """A new match: score, flags and convoy afresh; everyone back to their start."""
        match = self.match
        keep = (self.death_no, self.claim_no)
        for o in (list(self.npcs.values()) + self.marks + [ob for _, ob in self.rocks]
                  + ([self.convoy] if self.convoy else [])):
            o.dead = True
        g.objs[:] = [o for o in g.objs if not o.dead]
        self._match_reset()
        self.match = match
        self.death_no, self.claim_no = keep
        self._respawn(g, keep_npcs=False)
        self.opening = self._round_say()    # (every mode: ROUND, Brian, build 190)
        self.count_t = COUNTDOWN    # each match starts with the countdown
        if self.count_t > 0:
            g.speed = 0.0
        else:
            g.say(self.opening, 2.0)

    # ---- flying ----------------------------------------------------------------------

    def start(self, g):
        """Into the arena: an empty one, you at your start."""
        me = self.link.id
        if not self.flying:     # the roster: slot 0 the host, then the guests in order
            self.roster = {}    # (a server's game: the guests are slots 0-3, the server
            self.by_id = {}     # slot 0, heard but with no ship, so not in the roster)
            if self.role == JOIN and self.host_p is not None:
                self.slot = 1 + list(self.start_ids).index(me) if me in self.start_ids else 1
                self.host_p.slot = 0
                if not self.served:
                    self.roster[0] = self.host_p
            else:
                self.served = self.is_server
                self.slot = 0
            k = 1
            for i, gid in enumerate(self.start_ids):
                if gid == me:
                    continue
                p = self.players.get(gid)
                if p is None:
                    p = self.players[gid] = Player(gid)
                p.slot = i + k
                self.roster[i + k] = p
            for p in self.roster.values():
                self.by_id[p.id] = p
                p.ship = None
                p.pose = None
                p.fresh = False
                p.flag_label = None
                p.last_seq = None
                p.lost = False
                p.flags = 0
            self.match = 0          # a new game: its first match
            self._match_reset()
            self.field = self.make_field()
            self.kills = self.deaths = 0
            self.round = 1
            self.wins = [0] * MAX_SLOTS
            self._game_tally()
            self.final = bool(self.rounds) and self.rounds <= 1
            if self.role == JOIN and self.host_p is not None and self.served:
                self.by_id[self.host_p.id] = self.host_p    # heard (STATE, NPCS), no ship
            self.count_t = COUNTDOWN    # 3, 2, 1, GO on every screen (build 184)
        self.flying = True
        self.go = False
        self.rejoining = self.left_out = False      # (build 265: back in, or in anew)
        self.ended = None
        self.send_t = 0.0
        g.quiet = True
        g.objs[:] = []
        g.net = self
        g.rules.manual_ecm = True   # the ECM by hand in multiplayer (Brian, 2026-11-25)
        g.set_level(self.pirate_level)  # how the host's pirates fight (build 151)
        g.laser_rgb = _laser_rgb(self.laser)     # our chosen laser colour (build 182)
        ships.fit_play(g, ship_name(g, self.ship_of(self.ship_i, self.team_of(self.slot))),
                       LASER_KINDS[self.laser_i if self.laser_i < len(LASER_KINDS) else 0],
                       self.fit_i)          # as in the main game, the host's lasers and FITTED
                                                # host's laser on each mount (build 242)
        self.g = g
        self._respawn(g, keep_npcs=False)
        if self.count_t > 0:
            g.speed = 0.0           # held for the countdown
        # (kept, not said: the countdown's numbers took the message's place at once, so none
        # of these was ever seen; Brian, 2026-12-25, FIRST TO 5)
        self.opening = ""
        o = self.other
        if self.mode == DUEL:
            if o is not None and not self.deaths and not self.kills:
                self.opening = "VS " + o.name
        elif TEAMED[self.mode]:
            t = self.team_of(self.slot)
            thing = "STATION" if STATIONED[self.mode] else "CONVOY"
            what = ("DEFEND THE " if t == 0 else "RAID THE ") + thing if RAIDED[self.mode] else (
                TEAM_NAMES[t] + " TEAM")
            self.opening = what
        else:
            self.opening = MODE_NAMES[self.mode] + (": FIRST TO %d" % self.win_kills() if self.mode == FFA else "")
        if self.count_t <= 0 and self.opening:
            g.say(self.opening, 2.5)    # (no countdown: said as ever)

    def _respawn(self, g, keep_npcs=True, launch=False):
        """You at your start (after being destroyed, or a new match); the arena's rings,
        convoy and the host's ships kept where they are in the shared world."""
        keep = []
        if keep_npcs and g.anchor is not None:
            for o in self.npcs.values():
                if not o.dead and o in g.objs and o.kind == "ship":
                    x, y, z = g.world_point(o.x, o.y, o.z)
                    a = g.anchor
                    m = list(self._world_axis(a, o.m, 0) + self._world_axis(a, o.m, 3)
                             + self._world_axis(a, o.m, 6))
                    keep.append((o, x, y, z, m))
        if g.over or g.anchor is not None:
            g.reset()
        g.msg_t = 0.0           # (not reset's WAVE 1)
        g.quiet = True
        g.objs[:] = []
        g.speed = START_SPEED
        if launch and self.convoy is not None:     # out of the station's slot (+z), facing out
            z = self.convoy.bp.front + LAUNCH_OUT + 250.0 * self._mate(self.slot)
            g.set_anchor(*_pose(0.0, 0.0, z, 0.0, 0.0, 1.0))
        elif self.is_server:    # a server's own ship (no one sees it): parked far above
            g.set_anchor(*_pose(0.0, SERVER_PARK, 0.0, 0.0, 0.0, 1.0))
        else:                   # (a server's game: players 1-4 start where 0-3 would)
            ps = self.slot - 1 if self.served else self.slot
            g.set_anchor(*spawn_pose(self.mode, ps, self.mtime, self.team_of(self.slot),
                                     self._mate(self.slot), total=self.guard_time(),
                                     ships=len(self.start_ids) + (0 if self.served else 1),
                                     three_d=self.starts3d, ring_z=self.ring_z()))
        self.loadout(g)
        self.ghosts = {}
        self.incoming = {}
        self.watched = {}
        self.dead_here = False
        self.wants_launch = False
        self.respawn_t = self.dock_t = 0.0
        self.last_by = NOBODY
        self.last_by_t = 99.0
        self.ring_rel = None
        for p in self.roster.values():
            self._remove_ship(p)
        for o, x, y, z, m in keep:
            g.place(o, x, y, z, m)
            g.objs.append(o)
        for ident in list(self.npcs):
            if not self.hosting():      # the others' copies: placed again in the new anchor
                o = self.npcs[ident]
                o.fresh = True
                g.objs.append(o)
        self._make_marks(g)

    def _make_marks(self, g):
        """The rings (Capture Flag), the convoy and its station: placed in the shared world."""
        self.marks = []
        self.rings = [None, None]
        g.field = []
        if self.mode == CTF:
            bp = ring_blueprint()
            for k in (0, 1):
                o = game.Obj(bp, "mark", 0.0, 0.0, 0.0)
                o.rgb = TEAM_RGB[k]
                o.label = None      # the flags aren't named (Brian, 2026-11-25)
                o.world = (0, 0, int(self.ring_z()) if k else -int(self.ring_z()))
                self.rings[k] = o
                self.marks.append(o)
            self.rocks = rock_objs(g, self.field)   # the field (build 224): fixed, solid
            self._place_rocks(g)
        if GUARDED[self.mode] and not STATIONED[self.mode]:
            st = g.types.get("CORIOLIS") or g.types.get("DODO")
            if st is not None:
                o = game.Obj(st, "mark", 0.0, 0.0, 0.0)
                o.world = (0, 0, int(CONVOY_END) + 1500)   # (no name: Brian, build 162)
                self.marks.append(o)
        if GUARDED[self.mode]:
            c = self.convoy
            if c is None:
                bp = station_blueprint(self.station_i) if STATIONED[self.mode] else convoy_blueprint()
                if self.hosting():
                    c = game.Obj(bp, "convoy", 0.0, 0.0, 0.0)
                    c.energy = c.max_energy = self.convoy_energy()
                    if STATIONED[self.mode]:    # its shield, as much tougher in a raid
                        self.shield = self.shield_max = STATION_SHIELD * c.max_energy / STATION_ENERGY
                        c.energy += self.shield     # the shield is part of its energy (_shield_step)
                        self.last_energy = c.energy
                else:
                    c = game.Obj(bp, "npc", 0.0, 0.0, 0.0)
                    c.net_id = 0
                c.role = "trader"
                c.state = "trade"
                c.rgb = CONVOY_RGB
                c.label = None          # neither the station nor the convoy is named (builds 162-163)
                c.friend = not (RAIDED[self.mode] and self.team_of(self.slot) == 1)
                if not STATIONED[self.mode]:
                    c.box = solid_box(bp)   # solid: bounced off, never flown through (build 223)
                self.convoy = c
            if not c.dead and self.hp > 0:
                g.objs.append(c)
        for o in self.marks:
            g.objs.append(o)
        self._place_marks(g)
        self._place_convoy(g)

    def _place_rocks(self, g, f=None):
        """The rocks where they are in the world, turned by the match's time: all of them,
        or (f, a frame number) those whose turn it is, a few a frame (whole numbers)."""
        place_rocks(g, self.rocks, self.mtime, f)

    def _place_marks(self, g):
        for o in self.marks:
            x, y, z = o.world
            g.place_i(o, x, y, z, _IDENT_I)
        if self.rings[0] is not None:
            for k in (0, 1):
                self.rings[k].rgb = TEAM_RGB[k] if self.carrier[k] == NOBODY else TAKEN_RGB

    def _place_convoy(self, g):
        c = self.convoy
        if c is not None and not c.dead:
            g.place_i(c, 0, 0, 0 if STATIONED[self.mode] else int(convoy_z(self.mtime, self.guard_time())), _IDENT_I)

    def loadout(self, g):
        """Every life starts the same for everyone (Brian): shields and energy full, an
        ECM, a full missile rack, the lasers cool, nothing armed or locked."""
        g.ecm = True
        g.missiles = g.max_missiles if g.missile_bp else 0
        g.shield = 100.0
        g.hull = 100.0
        g.heat = 0.0
        g.hot = False
        g.armed = False
        g.lock = None
        g.locked = False
        g.bombs = 0             # no energy bomb: B is the ECM

    def respawn_time(self):
        """How long we wait to come back: RESPAWN, but in a raid the defenders sooner and
        the raiders longer for each one they have more (so the defenders aren't overwhelmed)."""
        if self.launches():
            return STATION_PENALTY      # the time penalty, then the launch tunnel
        if not RAIDED[self.mode]:
            return RESPAWN
        if self.team_of(self.slot) == 0:
            return DEFEND_RESPAWN
        d, r = self._counts()
        return RESPAWN + RAID_EXTRA_RESPAWN * max(0, r - d)

    def convoy_energy(self):
        """The convoy's energy: CONVOY_ENERGY, and in a raid a defender's worth more (the
        same again) for each raider more than there are defenders."""
        base = STATION_ENERGY if STATIONED[self.mode] else CONVOY_ENERGIES[self.convoy_level]
        if not RAIDED[self.mode]:
            return base
        d, r = self._counts()
        return base * (1 + max(0, r - d) / max(1, d))

    def again_by_c(self):
        """True if C on the end screen starts again; never since build 182 (a duel's
        ship comes back by itself too, RESPAWN, unless out of LIVES)."""
        return False

    def showing(self, g):
        """True while the end screen (over_lines) is up: destroyed, or a match result."""
        return g.over or (self.result != 0 and self.result_t > 0)

    def _edge_step(self, g, dt):
        """Capture Flag (DENSE since build 231; every field since build 264, Brian: "the out
        of bounds did not trip"): the sphere (field.sphere_r) is the playing field's edge,
        never drawn. Near it a warning; outside it RETURN TO FIELD and a count of EDGE_TIME; at
        0 we are out of the match (KILLED by DQ_SRC, sent by the usual path above next frame)."""
        if (self.mode != CTF or self.is_server or g.over
                or self.result or self._is_out(self.slot)):
            self.edge = 0
            self.edge_t = EDGE_TIME
            return
        pose = g.world_pose()
        if pose is None:
            return
        r = field.sphere_r(self.field_size, self.ring_z())
        d2 = pose[0] * pose[0] + pose[1] * pose[1] + pose[2] * pose[2]
        if d2 > r * r:
            if self.edge != 2:
                self.edge = 2
                self.edge_t = EDGE_TIME
                self.edge_n = -1
            self.edge_t -= dt
            n = int(self.edge_t) + 1
            if self.edge_t <= 0:
                self._leave_field(g)
            elif n != self.edge_n:      # (said and beeped once a second)
                self.edge_n = n
                g.say("RETURN TO FIELD %d" % n, 1.2)
                g.sfx("beep")
        elif d2 > (r - EDGE_WARN) * (r - EDGE_WARN):
            if self.edge != 1:
                if self.edge == 2:
                    g.say("BACK IN THE FIELD", 1.5)
                else:
                    g.say("FIELD EDGE: TURN BACK", 2.0)
                    g.sfx("beep")
                self.edge = 1
            self.edge_t = EDGE_TIME
        else:
            if self.edge == 2:
                g.say("BACK IN THE FIELD", 1.5)
            self.edge = 0
            self.edge_t = EDGE_TIME

    def _leave_field(self, g):
        """Out of time outside the field: destroyed, and out till the next match."""
        self.edge = 0
        self.edge_t = EDGE_TIME
        self.last_by = DQ_SRC
        self.last_by_t = 0.0
        god = g.god
        g.god = False               # (the DEBUG cheat doesn't save you from this)
        g.shield = 0.0
        g._hurt(1e6)
        g.god = god
        g.say("DISQUALIFIED", 3.0)

    def over_lines(self):
        """The end screen: (text, size, rgb) lines."""
        from . import cockpit as ck
        g = self.g
        if self.result and self.result_t > 0:
            return self._result_lines(ck)
        by = self.last_by if self.last_by_t < 10 else NOBODY
        who = ("BY " + self._name(by)) if by < MAX_SLOTS else ("BY PIRATES" if by == NPC_SRC else "")
        left = self.lives_left()
        if self.slot in self.dq:
            return (("DISQUALIFIED", 24, ck.RED), ("YOU LEFT THE FIELD", 13, ck.WHITE),
                    ("OUT TILL THE NEXT MATCH", 14, ck.YELLOW), ("F: leave game", 12, ck.GREY))
        if self._is_out(self.slot):
            when = ("OUT: NO LIVES LEFT", 14, ck.YELLOW)
        elif self.launches():
            when = ("LAUNCH IN %d" % (int(self.respawn_t) + 1), 14, ck.WHITE)
        else:
            when = ("BACK IN %d" % (int(self.respawn_t) + 1), 14, ck.WHITE)
        last = ("F: leave game", 12, ck.GREY) if left is None or left == 0 else (
            ("%d %s LEFT   F: leave" % (left, "LIFE" if left == 1 else "LIVES")), 12, ck.GREY)
        return (("DESTROYED", 24, ck.RED), (who, 13, self._rgb(by) if by < MAX_SLOTS else ck.WHITE),
                when, last)

    def f_leaves(self):
        """True while the screen says "F: leave game" with the ship still flying (a round's
        result, or disqualified): F (cancel) then leaves for the lobby (build 251)."""
        return bool(self.flying and ((self.result and self.result_t > 0) or self.slot in self.dq))

    def _result_lines(self, ck):
        """A round's end screen, said as it happens ("WIN", "WINS"; build 215), with our own
        tallies and nemesis (build 217). After the last round: GAME OVER; a one-round game just
        says who won it."""
        if self.final and self.rounds != 1:     # the last of several: the round, then the game
            who, plural, _ = self._game_won()
            game = "GAME DRAWN" if who is None else who + (" WIN" if plural else " WINS") + " THE GAME"
            kd = ("PIRATES %d  DEATHS %d" if COOPED[self.mode] else "KILLS %d  DEATHS %d") % (
                self.game_kills, self.game_deaths)
            out = (self._match_head(ck), ("GAME OVER", 14, ck.WHITE), (game, 13, ck.YELLOW),
                   (self._rounds_line(), 12, ck.WHITE), (kd, 12, ck.WHITE))
            n = self.nemesis()
            if n is not None:
                out += (("NEMESIS: %s (%d)" % (n[0], n[1]), 12, n[2]),)
            return out + (("LOBBY IN %d" % (int(self.result_t) + 1), 12, ck.GREY),)
        lines = self._round_lines(ck) + self._tally_lines(ck)
        if self.final:                          # a one-round game: no "round 1 of 1"
            return lines + (("GAME OVER", 14, ck.WHITE),
                            ("LOBBY IN %d" % (int(self.result_t) + 1), 12, ck.GREY))
        of = (" OF %d" % self.rounds) if self.rounds else ""
        lines += (("ROUND %d%s: NEXT IN %d" % (self.match + 1, of, int(self.result_t) + 1),
                   11, ck.GREY),)
        if len(lines) < 7:                      # (room for the hint)
            lines += (("F: leave game", 12, ck.GREY),)
        return lines

    def _round_lines(self, ck):
        """Who won the round and how, two lines."""
        r = self.result
        if r == DRAW:
            return (("DRAW", 22, ck.WHITE), ("TIME UP" if self.time_limit() and
                                             self.mtime >= self.time_limit() else "ALL OUT", 13,
                                             ck.GREY))
        if self.mode == FFA or self.mode == DUEL:
            s = r - 10
            who, plural = self._who(s)
            return ((who + (" WIN" if plural else " WINS"), 20, self._rgb(s)),)
        k = r - 1
        if GUARDED[self.mode]:
            if STATIONED[self.mode]:
                head = "STATION HELD" if k == 0 else "STATION LOST"
                why = ("PIRATES DOCKED %d" % self.docked) if self.docked > DOCK_LIMIT else (
                    "DEFENDERS ALL OUT" if k == 1 and self._side_out(0) else (
                        "RAIDERS ALL OUT" if k == 0 and self._side_out(1) else
                        "PIRATES DESTROYED %d" % sum(self.scores)))
            else:
                head = "CONVOY ARRIVED" if k == 0 else "CONVOY LOST"
                why = "PIRATES DESTROYED %d" % sum(self.scores)
            mine = self.team_of(self.slot) == k
            return ((head, 18, CONVOY_RGB), ("YOU WIN" if mine else "YOU LOSE", 16,
                                             ck.GREEN if mine else ck.RED),
                    (why, 12, ck.WHITE))
        name, _ = self._side(k)
        return ((name + " WINS", 18, TEAM_RGB[k]),
                ("%d - %d" % (self.team[0], self.team[1]), 16, ck.WHITE))

    def _match_head(self, ck):
        """The last round's result in one line (above the game's on the final screen)."""
        r = self.result
        if r == DRAW:
            return ("ROUND DRAWN", 14, ck.WHITE)
        if r >= 10:
            s = r - 10
            who, plural = self._who(s)
            return (who + (" WIN" if plural else " WINS") + " THE ROUND", 12, self._rgb(s))
        k = r - 1
        name, plural = self._side(k)
        return (name + (" WIN" if plural else " WINS") + " THE ROUND", 12,
                self.team_rgb(k) if TEAMED[self.mode] else CONVOY_RGB)

    def _rgb(self, slot):
        """How a slot's ship is drawn: its team's colour, or its owner's paint."""
        if TEAMED[self.mode]:
            return self.team_rgb(self.team_of(slot))
        if slot == self.slot:
            return colour_rgb(self.colour)
        p = self.roster.get(slot)
        return colour_rgb(p.colour if p is not None else 0)

    def hud(self):
        """The line along the top in flight: [(text, x, rgb)] (with a fourth, how far below
        the first line, for a second), or () (a duel). Made again only when something
        changes, or each second for the clock."""
        c = self.hud_cache
        if c is not None and self.hud_t > 0:
            return c
        self.hud_t = 1.0
        from . import cockpit as ck
        m = self.mode
        if m == FFA or m == DUEL:
            best = max(self.scores)
            c = (("KILLS %d  BEST %d/%d" % (self.scores[self.slot], best, self.win_kills()), 0, ck.WHITE),)
        elif m == TEAMS or m == CTF:
            c = (("%s %d" % (TEAM_NAMES[0], self.team[0]), -30, TEAM_RGB[0]),
                 ("%s %d" % (TEAM_NAMES[1], self.team[1]), 30, TEAM_RGB[1]))
        elif STATIONED[m]:
            left = max(0, int(self.guard_time() - self.mtime))
            c = (("STATION %d%%  %d:%02d" % (self.hp * 100 // 255, left // 60, left % 60), 0, CONVOY_RGB),
                 ("SHIELD %d%%  DOCKED %d/%d" % (self.shield_b * 100 // 255, self.docked, DOCK_LIMIT), 0,
                  ck.RED if self.docked >= DOCK_LIMIT or self.shield_b == 0 else ck.WHITE, 13))
        else:
            left = max(0, int(self.guard_time() - self.mtime))
            c = (("CONVOY %d%%  %d:%02d" % (self.hp * 100 // 255, left // 60, left % 60), 0,
                  CONVOY_RGB),)
        if not GUARDED[m] and self.time_limit():     # the fights' TIME
            left = max(0, int(self.time_limit() - self.mtime))
            c = c + (("%d:%02d" % (left // 60, left % 60), 0, ck.GREY, 13),)
        self.hud_cache = c
        self.rows = self._rows(ck)
        return c

    def team_mark(self):
        """Our team in a team mode (build 263, Brian: shown under the Pi's left-hand bars):
        (its name as the pages say it, its colour); None in the other modes."""
        if not TEAMED[self.mode]:
            return None
        t = self.team_of(self.slot)
        if t not in (0, 1):
            return None
        return team_label(self.mode, t), self.team_rgb(t)

    def flag_lamp(self):
        """Capture Flag's lamp on the cockpit (build 225): the colour of the flag we carry
        (the other team's), False while we carry none; None in the other modes (no lamp)."""
        if self.mode != CTF:
            return None
        for k in (0, 1):
            if self.carrier[k] == self.slot:
                return TEAM_RGB[k]
        return False

    def hud_rows(self):
        """The line along the top as cockpit.draw_net_line draws it (build 163: gauges and
        rectangle digits, no text, which costs ~4-12 ms a call on the badge): a tuple of
        (kind, x, dy, a, b, rgb), dy below the line's top. kind "bar": a bar a wide, b full
        (0-1); "num": the number a, aligned by b (-1 left, 0 centre, 1 right); "clock": a
        seconds as m:ss from x; "pips": b marks, the first a lit;
        "of": /b, right after the number a that starts at x. Made with hud()."""
        self.hud()
        return self.rows

    def _rows(self, ck):
        m = self.mode
        rows = self._fight_rows(ck)
        if rows is not None:
            if self.time_limit():       # the fights' TIME: a clock under the score
                left = max(0, int(self.time_limit() - self.mtime))
                rows += (("clock", -14, 14, left, 0, ck.GREY),)
            return rows
        left = max(0, int(self.guard_time() - self.mtime))
        x = 0 if COOPED[m] else 12      # centred (Brian): a raid's has no number at the right
        rows = (("bar", x - 58, 3, 52, self.hp / 255.0, CONVOY_RGB),   # the station's or convoy's energy
                ("clock", x + 4, 0, left, 0, ck.WHITE))
        if STATIONED[m]:        # its shield, and the pirates docked (DOCK_LIMIT marks)
            rows += (("bar", x - 58, 16, 52, self.shield_b / 255.0, ck.CYAN),
                     ("pips", x + 6, 15, self.docked, DOCK_LIMIT, ck.RED))
        if COOPED[m]:           # the pirates you have destroyed (build 279), in your colour
            rows += (("num", 58, 0, self.scores[self.slot], 1, self._rgb(self.slot)),)
        return rows

    def _fight_rows(self, ck):
        """The fights' score rows, or None for a guarded mode."""
        m = self.mode
        if m == FFA or m == DUEL:   # your kills, a bar, the best
            me, best, win = self.scores[self.slot], max(self.scores), self.win_kills()
            x = 5 * (len(str(me)) - len(str(best)))     # the whole line centred (Brian), a
            if m == FFA:                                # digit being 10 wide
                x -= 5 * len(str(win)) + 5
            rows = (("num", x - 8, 0, me, 1, self._rgb(self.slot)),
                    ("bar", x - 1, 2, 2, 1.0, ck.GREY),
                    ("num", x + 8, 0, best, -1, ck.GREY))
            if m == FFA:            # of how many: 3/5 (Brian, build 281)
                rows += (("of", x + 8, 0, best, win, ck.GREY),)
            return rows
        if m == TEAMS or m == CTF:
            return (("num", -30, 0, self.team[0], 0, TEAM_RGB[0]),
                    ("num", 30, 0, self.team[1], 0, TEAM_RGB[1]))
        return None

    def compass(self):
        """What the compass points at: an Obj in our game, and its colour; or None."""
        if self.mode == CTF and self.rings[0] is not None:
            t = self.team_of(self.slot)
            k = t if self.carrier[1 - t] == self.slot else 1 - t   # carrying: home
            return self.rings[k], TEAM_RGB[k]
        if GUARDED[self.mode] and self.convoy is not None and not self.convoy.dead:
            return self.convoy, CONVOY_RGB
        return None

    def stop(self, g):
        """Out of the arena (to the title, or the game ended): practice's game again; back
        to the lobby. Leaving, say so (END), so the others know at once."""
        if self.flying and self.roster and self.ended is None:
            for _ in range(END_TIMES):
                self._say(FLYING, END_PKT)
        was_ended = self.ended is not None
        out = self.flying and self._is_out(self.slot)
        if self.ended is not None:
            self.notice = self.ended
            self.notice_t = NOTICE_FOR
        self.ended = None
        # a party (build 264, Brian: "when party mode on when player/server quit game should
        # return to the server lobby"): the host hosts again, a guest asks its host again
        # (unless it has gone), instead of the MULTIPLAYER page
        # and a server's game left while it is on (build 265): its waiting room, from which
        # we may go back in (unless we left it out of the match)
        back = None
        h = self.host_p
        if self.role == JOIN and h is not None and h.t < GONE and (
                self.party_game or (self.served and not was_ended)):
            back = h
        elif self.party_game and self.role == HOST:
            back = self.mode
        if g is not None:
            if self.held:
                g.god = self.god_was
            self.held = False
            g.weapons_off = False
            g.quiet = False
            g.anchor = None
            g.net = None
            g.rules.manual_ecm = g.rules.hardcore   # practice's own again
            g.laser_rgb = None
            g.field = []
            g.objs[:] = [o for o in g.objs if o.kind not in _NET_KINDS
                         and getattr(o, "net_id", 0) == 0]
        for p in self.roster.values():
            p.ship = None
        self.g = None
        self.kills = self.deaths = 0
        self.round = 1
        self.flying = False
        self.start_t = 0.0
        self.results_t = 0.0
        self.roster = {}
        self.by_id = {}
        self._match_reset()
        self.leave()
        if isinstance(back, Player):
            self.join(back)
            self.left_out = out
        elif back is not None:
            self.host(back)

    def flight_step(self, g, dt):
        """Each flight frame, after Game.step (paused too, so the link stays up)."""
        if g.anchor is None:            # the game was reset: C after being destroyed (a duel)
            o = self.other
            if self.mode == DUEL and self.dead_here and o is not None:  # the next round, for both
                self.round += 1
                struct.pack_into(NEXT_FMT, self.pkt, 0, netplay.MAGIC, NEXT_PKT, 0, self.round)
                for _ in range(AGAIN):
                    self.link.send(memoryview(self.pkt)[:struct.calcsize(NEXT_FMT)])
                self.start(g)
                g.say("ROUND %d" % self.round, 2.0)
            else:
                self.start(g)
        self._age(dt)
        self._hear()
        if self.ended is not None or g.anchor is None:
            return
        self._hold(g)
        host = self.hosting()
        if self.count_t <= 0:           # (the match's clock waits for the countdown)
            self.mtime += dt
        self.last_by_t += dt
        self.hud_t -= dt
        if self.start_t > 0:            # host: START again, in case a guest missed it
            self.start_t -= dt
            self.start_gap -= dt
            if self.start_gap <= 0:
                self.start_gap = START_EVERY
                self._send_start()
        if self.results_t > 0:          # a server: RESULTS again, as START
            self.results_t -= dt
            self.results_gap -= dt
            if self.results_gap <= 0:
                self.results_gap = START_EVERY
                for pkt in self.results_out:
                    self.link.send(pkt)
        self.hello_t -= dt
        if self.hello_t <= 0:           # now and then, so the lobby knows we are busy
            self.hello_t = FLY_HELLO_EVERY
            self._say(FLYING)
        # send our pose SEND_HZ times a second
        self.send_t -= dt
        if self.send_t <= 0:
            self.send_t += 1.0 / SEND_HZ
            if self.send_t < 0:
                self.send_t = 0.0
            self.seq = (self.seq + 1) & 0xFFFF
            flags = ((netplay.DEAD if g.over else 0) | (netplay.FIRING if g.beam > 0 else 0)
                     | ((g.shots_fired & 7) << netplay.SHOT_SHIFT)    # (the shots: build 220)
                     | ((g.view & 3) << netplay.VIEW_SHIFT))         # (the view: build 243)
            netplay.pack_pose(self.buf, self.slot, self.seq, g.world_pose(), g.speed, flags)
            if not self.is_server:      # a server has no ship to show
                self.link.send(self.buf)
        for key in (list(self.incoming) if self.incoming else ()):  # their missiles here: hit us, or our ECM got them
            mo = self.incoming[key]
            if mo.dead:
                del self.incoming[key]
                if not mo.ecmed and not mo.rocked:
                    self.last_by = key[0]
                    self.last_by_t = 0.0
                self._gone(key[1], GONE_ECM if mo.ecmed else (GONE_ROCK if mo.rocked else GONE_HIT),
                           key[0])
        for n in (list(self.ghosts) if self.ghosts else ()):    # our copies that reached them, or ran out
            if self.ghosts[n].dead:
                del self.ghosts[n]
        for key in (list(self.watched) if self.watched else ()):     # others' copies likewise
            if self.watched[key].dead:
                del self.watched[key]
        self._edge_step(g, dt)          # (before: leaving the field sends KILLED this frame)
        if g.over and not self.dead_here:
            self.dead_here = True
            self.deaths += 1
            if True:                    # (every mode since build 182: the host scores a duel too)
                self.respawn_t = self.respawn_time()
                by = self.last_by if self.last_by_t < 10 else NOBODY
                self.death_no = (self.death_no + 1) & 0xFFFF
                struct.pack_into(KILLED_FMT, self.pkt, 0, netplay.MAGIC, KILLED_PKT, by, self.death_no)
                for _ in range(AGAIN):
                    self.link.send(memoryview(self.pkt)[:struct.calcsize(KILLED_FMT)])
                self._killed(self.slot, by)
        elif not g.over:
            self.dead_here = False
        if g.over and not self._is_out(self.slot) and not self.wants_launch and not self.result:
            self.respawn_t -= dt
            if self.respawn_t <= 0:
                if self.launches():
                    self.wants_launch = True    # ace: the launch tunnel, then launched()
                else:
                    self._respawn(g)
                    return
        h = self.host_p
        if self.served and not host and h is not None and h.t >= GONE_END:
            self._drop(h, "LOST")       # the server not heard for a long while
            return
        if self.count_t > 0:            # 3, 2, 1, GO: everyone waits at their start
            self._countdown(g, dt)
            for p in list(self.roster.values()):
                self._show_player(g, p, dt)
            return
        if self.dock_t > 0:             # docked: held at our start, then off again
            self.dock_t -= dt
            g.speed = START_SPEED if self.dock_t <= 0 else 0.0
            g.beam = 0
        if self.result and self.result_t > 0:
            self.result_t -= dt
            if self.result_t <= 0 and self.final:   # the last match: the game is over, the lobby
                self._end(self.final_text())
                return
            if self.result_t <= 0 and host:     # the next match
                self.match = (self.match + 1) & 0xFF
                self._new_match(g)
                self.state_t = 0.0
            elif self.result_t > 0:     # MATCH OVER: held where we are, guns quiet
                g.speed = 0.0
                g.beam = 0
        if host:
            self._host_step(g, dt)
        else:
            self._show_npcs(g, dt)
        self._mode_step(g, dt)
        if self.dock_t <= 0 and self.shield_b == 0 and self.raiding() and self._docking(g):
            return                      # (at our start again: the others are placed next frame)
        for p in list(self.roster.values()):
            self._show_player(g, p, dt)

    def _docking(self, g):
        """A raider, the station's shield down: into the slot slowly enough, docked. Back at
        our start for the usual wait; the host counts it. True if we docked."""
        c = self.convoy
        if g.over or self.result or c is None or c.dead or c.ram_t > 0:
            return False                # (ram_t: just crashed into it, which slows us too)
        ax, ay, az = int(c.x), int(c.y), int(c.z)
        if not (-DOCK_HINT < ax < DOCK_HINT and -DOCK_HINT < ay < DOCK_HINT and -DOCK_HINT < az < DOCK_HINT):
            return False
        x, y, z, m = g.world_pose()     # the station at 0, its slot to +z
        d = math.sqrt(x * x + y * y + z * z)
        if z < game.SLOT_CONE_B * d or -m[8] < game.HEAD_B:
            return False                # not in front of the slot, or not heading in
        if g.speed > game.DOCK_SPEED:
            if g.msg_t <= 0 or g.msg == "SHIELDS DOWN: DOCK NOW":
                g.say("SLOW DOWN TO DOCK", 1.0)
            return False
        if d > max(c.bp.front, c.bp.crash_r) + DOCK_REACH:
            return False
        wait = self.respawn_time()
        self._respawn(g)
        g.speed = 0.0
        self.dock_t = wait
        g.say("YOU DOCKED", 2.5)
        g.sfx("beep")
        self._send_claim(DOCK, 0)
        return True

    def _countdown(self, g, dt):
        """The countdown before a match: our ship held at its start, the number said on
        screen each second, GO at the end; then the start speed."""
        was = int(self.count_t + 0.999)
        self.count_t -= dt
        g.speed = 0.0
        g.beam = 0
        now = int(self.count_t + 0.999)
        if self.count_t <= 0:
            self.count_t = 0.0
            g.speed = START_SPEED
            g.say("GO!", 1.0)
        elif now != was or g.msg is None or not g.msg.isdigit():
            g.say(str(now), 1.0)

    def frozen(self):
        """True while every ship is held (ace gives the flight no controls): the countdown,
        and a match's result screen (build 187, Brian: no fighting on MATCH OVER). And ours
        alone for the wait after docking (build 282)."""
        return self.count_t > 0 or self.dock_t > 0 or (self.result != 0 and self.result_t > 0)

    def _hold(self, g):
        """Held ships come to no harm: the game's own god flag while held (pirates' lasers,
        missiles, ramming), the cheat's own setting put back after."""
        held = self.frozen()
        g.weapons_off = held    # every frame (Game.reset doesn't keep it): no weapons or targeting,
                                # ours or the pirates', until GO (build 203)
        if held != self.held:
            self.held = held
            if held:
                self.god_was = g.god
                g.god = True
            else:
                g.god = self.god_was

    def _host_step(self, g, dt):
        m = self.mode
        if m == CTF and (self.dq or self.out) and (self.carrier[0] != NOBODY or self.carrier[1] != NOBODY):
            carrier = [NOBODY if self._is_out(c) else c for c in self.carrier]
            if carrier != self.carrier:     # out of the match (disqualified, no lives left):
                self._set_state(self.match, self.result, self.mtime, self.scores,  # its flag
                                self.team, carrier, self.hp)    # goes home (build 263, Brian)
        if not GUARDED[m] and self.result == 0:     # LIVES and TIME (build 182)
            r = self._end_result()
            if r:
                self._set_state(self.match, r, self.mtime, self.scores, self.team,
                                self.carrier, self.hp)
        if GUARDED[m]:
            c = self.convoy
            if self.result == 0:
                if c is not None and c.dead:
                    self._set_state(self.match, 2, self.mtime, self.scores, self.team,
                                    self.carrier, 0)
                elif self._side_out(0):         # fixed lives, every defender out: lost
                    self._set_state(self.match, 2, self.mtime, self.scores, self.team,
                                    self.carrier, self.hp)
                elif RAIDED[m] and self._side_out(1):   # every raider out: held
                    self._set_state(self.match, 1, self.mtime, self.scores, self.team,
                                    self.carrier, self.hp)
                elif self.docked > DOCK_LIMIT:      # too many got in: the station is lost
                    self._set_state(self.match, 2, self.mtime, self.scores, self.team,
                                    self.carrier, self.hp)
                elif self.mtime >= self.guard_time():
                    self._set_state(self.match, 1, self.mtime, self.scores, self.team,
                                    self.carrier, self.hp)
                elif c is not None:
                    if STATIONED[m]:
                        self._shield_step(g, c, dt)
                    # rounded (build 162): the badge's floats are 32-bit, and its own energy
                    # worked out as total less shield is a hair under full when unhurt (99%)
                    e = self.hull(c)
                    hp = min(255, max(1, int(e * 255 / c.max_energy + 0.5))) if e > 0 else 0
                    if hp != self.hp:
                        self.hp = hp
                        self.hud_cache = None
                self.wave_t -= dt
                if self.wave_t <= 0:
                    self.wave_t = WAVE_EVERY
                    self._spawn_pirates(g)
                if self.flank_n > 0:        # the rest of the wave, from round about
                    self.flank_t -= dt
                    if self.flank_t <= 0:
                        self._flankers(g)
                if c is not None and not STATIONED[m] and not c.dead:
                    self._solid_convoy(g, c)    # pirates bounce off it (build 223)
            scores = None
            gone = None                 # (no copy of the list each frame: build 163)
            objs = g.objs
            for ident, o in self.npcs.items():
                if o.dead or o not in objs:
                    if gone is None:
                        gone = []
                    gone.append(ident)
            for ident in (gone or ()):  # ours destroyed: send them (to explode), score them
                o = self.npcs[ident]
                if o.dead or o not in g.objs:
                    del self.npcs[ident]
                    if not o.dead:
                        continue
                    if o.docked:        # got into the station: gone, no score
                        self.npc_dead.append([ident, o.net_type, DEAD_FOR, DOCKED])
                        self.docked += 1
                        self.hud_cache = None
                        self.state_t = 0.0
                        g.say("PIRATE DOCKED %d/%d" % (self.docked, DOCK_LIMIT), 2.0)
                        continue
                    self.npc_dead.append([ident, o.net_type, DEAD_FOR, netplay.DEAD])
                    if scores is None:
                        scores = list(self.scores)
                    s = getattr(o, "net_killer", 0)
                    if s < MAX_SLOTS and self.result == 0:  # (not once the round is over)
                        scores[s] += 1
            if scores is not None:
                self._set_state(self.match, self.result, self.mtime, scores, self.team,
                                self.carrier, self.hp)
            if self.npc_dead:
                old = False
                for d in self.npc_dead:
                    d[2] -= dt
                    if d[2] <= 0:
                        old = True
                if old:
                    self.npc_dead = [d for d in self.npc_dead if d[2] > 0]
            if self.npc_missiles:
                for key in list(self.npc_missiles):
                    mo = self.npc_missiles[key]
                    if mo.dead:
                        del self.npc_missiles[key]
                        self._gone(key[1], GONE_HIT, key[0])
            self.npc_t -= dt
            if self.npc_t <= 0:
                self.npc_t = NPC_EVERY
                self._send_npcs(g)
        self.state_t -= dt
        if self.state_t <= 0:
            self.state_t = STATE_EVERY
            self._send_state()

    def _mode_step(self, g, dt):
        """The rings (and passing through them) and the convoy, each frame."""
        f = g.frame             # (whole numbers: a float a frame is garbage on the badge)
        if f % MARK_FRAMES == 0:        # the world's turning drifts them a little: put back
            self._place_marks(g)
        if self.rocks:                  # and the rocks, a few each frame (build 224)
            self._place_rocks(g, f)
        c = self.convoy
        if c is not None and not c.dead:
            back = c not in g.objs and self.hp > 0
            if back:
                g.objs.append(c)
            # the station stays put: with the marks; the convoy moves: every few frames
            if back or f % (MARK_FRAMES if STATIONED[self.mode] else CONVOY_FRAMES) == 0:
                self._place_convoy(g)
        if self.mode != CTF or g.over or self.result:
            return
        x, y, z = g.world_pose()[:3]
        rz = self.ring_z()
        rel = (z + rz, z - rz)          # through each ring's plane (team 0's at -ring_z)
        was = self.ring_rel
        self.ring_rel = rel
        if was is None or x * x + y * y >= RING_PASS * RING_PASS:
            return
        t = self.team_of(self.slot)
        for k in (0, 1):
            if (was[k] < 0) != (rel[k] < 0):
                if k != t and self.carrier[k] == NOBODY:
                    self._send_claim(TAKE, k)
                elif k == t and self.carrier[1 - t] == self.slot:
                    self._send_claim(CAPTURE, k)

    def _send_claim(self, what, ring):
        if self.hosting():
            self._claim(self.slot, what, ring)
            return
        self.claim_no = (self.claim_no + 1) & 0xFFFF
        struct.pack_into(CLAIM_FMT, self.pkt, 0, netplay.MAGIC, CLAIM_PKT, what, ring, self.claim_no)
        for _ in range(AGAIN):
            self.link.send(memoryview(self.pkt)[:struct.calcsize(CLAIM_FMT)])

    def _show_player(self, g, p, dt):
        """Another player's ship: placed when a pose comes (in whole numbers, Game.place_i);
        between poses the game moves it along its nose (Game._think) and with your flight."""
        if p.t >= GONE_END:
            self._drop(p, "LOST")       # not heard for a long while: gone without a word
            return
        duel = self.mode == DUEL
        if p.pose is None or p.t >= LOST:
            if p.ship is not None:
                self._remove_ship(p)
                if p.pose is not None and not p.lost:
                    p.lost = True
                    g.say("LINK LOST" if duel else p.name + " LINK LOST", 2.0)
            return
        if p.lost:
            p.lost = False
            g.say("LINK BACK" if duel else p.name + " LINK BACK", 1.5)
        if p.flags & netplay.DEAD:      # they are destroyed: an explosion, once
            s = p.ship
            if s is not None:
                self._remove_ship(p)
                g._boom(s.x, s.y, s.z, 8 + 2 * min(s.bp.explosions, 6))
                g.sfx("explode")
            return
        s = p.ship
        new = s is None
        if s is None:
            bp = g.types.get(ship_name(g, self.ship_of(p.ship_i, self.team_of(p.slot))))  # theirs
                                                    # (or the host's for their side), own size
            if bp is None:
                bp = next(b for b in g.types.values() if b.energy and b.name != "MISSILE")
            s = p.ship = game.Obj(bp, "player", 0.0, 0.0, 0.0)
            s.area = player_area(g, bp)
            s.net_slot = p.slot
            s.rgb = self._rgb(p.slot)
            s.beam_rgb = _laser_rgb(getattr(p, "laser", LASER_STANDARD))
            s.friend = ((TEAMED[self.mode] and self.team_of(p.slot) == self.team_of(self.slot))
                        or COOPED[self.mode]) and not self.ff_game    # (FRIENDLY FIRE: a target)
        if s not in g.objs:
            g.objs.append(s)
            new = True
        carrying = self.mode == CTF and p.slot in self.carrier
        if new or p.flag_label is not carrying:     # (a new string only when it changes)
            p.flag_label = carrying
            s.label = p.name + " *FLAG*" if carrying else p.name
        if new or p.fresh:
            p.fresh = False
            x, y, z, speed = p.pose
            g.place_i(s, x, y, z, p.pose_m)
            s.speed = speed
        if p.flags & netplay.FIRING:    # their laser: at you, or at someone else (2026-12-08)
            self._beam_at_me(s, (p.flags >> netplay.VIEW_SHIFT) & 3, True)


_IDENT = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]
_IDENT_I = (16384, 0, 0, 0, 16384, 0, 0, 0, 16384)     # the same x 16384 (Game.place_i)
_NET_KINDS = ("player", "npc", "convoy", "mark")


def _laser_rgb(i):
    """A laser colour number as drawn (cockpit.laser_rgb), None for STANDARD."""
    from . import cockpit
    return cockpit.laser_rgb(i)


def _c16(v):
    v = int(v)
    return 32767 if v > 32767 else (-32768 if v < -32768 else v)
