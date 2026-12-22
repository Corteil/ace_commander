#!/bin/bash
# Ace Commander on a Raspberry Pi (Raspberry Pi OS with the desktop): install, or update.
#
#   curl -sSL https://raw.githubusercontent.com/Corteil/ace_commander/main/hosts/pi/setup_pi.sh | bash
#
# or with options:  ... | bash -s -- --elite /media/pi/STICK --bridge
#
# It installs git and pygame, clones the game into ~/ace_commander (or updates it with
# git pull if it is there; a copied folder that isn't a clone is left as it is), and puts
# two shortcuts on the desktop and in the menu's Games: "AC: Play" and "AC: Server / Watch".
# Run it again on every Pi to update them all to the same version (the lobby shows
# UPDATE REQUIRED for a player on another version).
#
# Options:
#   --dir DIR       where the game goes (default ~/ace_commander; keep the name ace_commander)
#   --branch NAME   the branch to clone (default main)
#   --elite DIR     copy your own ship_data.py and game_data.py from DIR (e.g. a USB stick);
#                   without them the game's own ships and galaxy are used
#   --bridge        also install pyserial and add "AC: Play with Badges" (--bridge --duel:
#                   only one Pi in a game should run that one, with an ESP-NOW Link badge)
#   --debug         the DEBUG menu (cheats) in the Play shortcut
#   --no-shortcuts  install or update only
set -euo pipefail

REPO=https://github.com/Corteil/ace_commander.git
DIR="$HOME/ace_commander"
BRANCH=main
ELITE=""
BRIDGE=0
DEBUG=""
SHORTCUTS=1

while [ $# -gt 0 ]; do
    case "$1" in
        --dir) DIR="$2"; shift 2 ;;
        --branch) BRANCH="$2"; shift 2 ;;
        --elite) ELITE="$2"; shift 2 ;;
        --bridge) BRIDGE=1; shift ;;
        --debug) DEBUG=" --debug"; shift ;;
        --no-shortcuts) SHORTCUTS=0; shift ;;
        -h|--help) sed -n '2,25p' "$0" 2>/dev/null || true; exit 0 ;;
        *) echo "unknown option: $1 (try --help)"; exit 1 ;;
    esac
done

if [ "$(basename "$DIR")" != "ace_commander" ]; then
    echo "The folder must be called ace_commander (got $DIR)"; exit 1
fi

say() { printf '\n== %s\n' "$*"; }

say "Packages"
PKGS="git python3-pygame"
[ $BRIDGE = 1 ] && PKGS="$PKGS python3-serial"
missing=""
for p in $PKGS; do
    dpkg -s "$p" >/dev/null 2>&1 || missing="$missing $p"
done
if [ -n "$missing" ]; then
    sudo apt-get update
    sudo apt-get install -y $missing
else
    echo "already installed: $PKGS"
fi

say "The game"
if [ -d "$DIR/.git" ]; then
    git -C "$DIR" fetch --quiet origin
    git -C "$DIR" checkout --quiet "$BRANCH"
    git -C "$DIR" pull --ff-only --quiet origin "$BRANCH"
    echo "updated $DIR"
elif [ -d "$DIR" ]; then
    echo "$DIR is there but isn't a git clone: left as it is (a copied folder)"
else
    git clone --quiet --branch "$BRANCH" "$REPO" "$DIR"
    echo "cloned into $DIR"
fi
[ -f "$DIR/hosts/pi/run.py" ] || { echo "no hosts/pi/run.py in $DIR"; exit 1; }
if [ -d "$DIR/.git" ]; then
    echo "version: $(git -C "$DIR" log -1 --format='%h %cd' --date=short)"
fi

if [ -n "$ELITE" ]; then
    say "Elite's files"
    for f in ship_data.py game_data.py; do
        [ -f "$ELITE/$f" ] || { echo "no $f in $ELITE"; exit 1; }
    done
    cp "$ELITE/ship_data.py" "$ELITE/game_data.py" "$DIR/"
    echo "copied ship_data.py and game_data.py (they stay out of git: .gitignore)"
fi

say "Check"
PYGAME_HIDE_SUPPORT_PROMPT=1 python3 -c "import pygame" 2>/dev/null && echo "pygame ok" || { echo "pygame doesn't import"; exit 1; }

if [ $SHORTCUTS = 1 ]; then
    say "Shortcuts"
    ICON_DIR="$HOME/.local/share/icons"
    APPS="$HOME/.local/share/applications"
    DESK="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
    mkdir -p "$ICON_DIR" "$APPS" "$DESK"
    ICON="$ICON_DIR/ace-commander.png"
    cp "$DIR/hosts/pi/icon.png" "$ICON"

    shortcut() {    # file name, Name, Comment, run.py options
        local f="$1.desktop"
        cat > "$APPS/$f" <<EOF
[Desktop Entry]
Type=Application
Name=$2
Comment=$3
Exec=python3 $DIR/hosts/pi/run.py $4
Path=$DIR
Icon=$ICON
Terminal=false
Categories=Game;
StartupNotify=false
EOF
        cp "$APPS/$f" "$DESK/$f"
        chmod +x "$APPS/$f" "$DESK/$f"
        gio set "$DESK/$f" metadata::trusted true 2>/dev/null || true
        echo "$2  ($f)"
    }
    shortcut ace-commander "AC: Play" \
        "Play Ace Commander; MULTIPLAYER on the title screen plays computers on this network" \
        "--hd --sound --duel --wide$DEBUG"
    shortcut ace-commander-spectate "AC: Server / Watch" \
        "Host a game as the server with no ship (up to four players join), or watch one" \
        "--hd --spectate --duel"
    shortcut ace-commander-desk "AC: Server (2 screens)" \
        "The server with a director's desk here and the match alone on a second screen or window" \
        "--hd --spectate --duel --two-screens"
    shortcut ace-commander-photo "AC: Photo Mode" \
        "Place ships, fire lasers and missiles, play it slowly or a frame at a time, save pictures" \
        "--photo"
    if [ $BRIDGE = 1 ]; then
        shortcut ace-commander-bridge "AC: Play with Badges" \
            "Play with badges (ESP-NOW Link badge on USB) and computers; one Pi a game" \
            "--hd --sound --bridge --duel --wide$DEBUG"
    fi
fi

say "Done"
echo "Start it from the desktop, or: python3 $DIR/hosts/pi/run.py --duel --sound --hd"
echo "Every Pi in a game needs the same version and the same network (UDP port 47001;"
echo "Wi-Fi with client isolation, as many guest networks have, blocks it)."
