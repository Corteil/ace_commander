"""The multiplayer awards' names and reasons (build 221; picked by the server's tally,
hosts/pi/tally.py, plans/MULTIPLAYER_EXTRAS.md). Shared so a player's YOUR RESULTS page can
name the awards the server's RESULTS packet sends as a mask (bit n: award n). Keep the
order and add new ones at the end: older numbers must keep their meaning. Imports nothing,
and only the results page imports it.
"""
NAMES = ("GRIM REAPER", "SITTING DUCK", "CANNON FODDER", "MISSILE MAGNET", "ECM WIZARD",
         "SHARPSHOOTER", "SPRAY AND PRAY", "SURVIVOR", "KAMIKAZE", "PIRATE HUNTER",
         "FLAG RUNNER", "GUARDIAN", "TRAITOR", "GHOST", "MOSTLY HARMLESS", "SLOTH",
         "MARATHON RUNNER", "CAN'T HIT A BARN DOOR")
WHY = ("the most kills", "destroyed sitting still", "the most deaths",
       "the most missiles taken", "the most missiles beaten by ECM",
       "the best laser accuracy", "the most shots missed",
       "the longest life", "the most crashes", "the most pirates destroyed",
       "the most flags captured", "the most pirates stopped near the convoy",
       "destroyed a team-mate", "no hits taken", "the fewest kills",
       "the slowest flying", "the furthest flown", "the worst laser accuracy")


def of_mask(mask):
    """The award numbers in a mask, lowest first."""
    return [i for i in range(len(NAMES)) if mask >> i & 1]
