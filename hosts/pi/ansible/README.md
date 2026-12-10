# Ace Commander on all the Pi 500s at once (Ansible)

`playbook.yml` does what `../setup_pi.sh` does, on every Pi in one go from one computer
over SSH: git and pygame installed, the game cloned into `~/ace_commander` or updated to the
branch's latest (fast-forward only; a copied folder that isn't a clone is left alone), your
Elite files copied if you give them, and the shortcuts on the desktop and in the menu's Games
("AC: Play", "AC: Server / Watch", "AC: Server (2 screens)", and "AC: Play with Badges" on a
Pi with `ac_bridge=true`). At the end it prints each Pi's version and fails if they differ
(the lobby shows UPDATE REQUIRED to a player on another version).

## Once

On the computer you run it from (any Pi will do):

    sudo apt install ansible            # or: pipx install ansible-core

On each Pi 500: Raspberry Pi Configuration > Interfaces > SSH on. Then from the computer, once
per Pi, so it logs in without a password:

    ssh-keygen -t ed25519               # only if you have no key yet (~/.ssh/id_ed25519)
    ssh-copy-id pi@pi500-1.local

Copy the inventory and put in your Pis (names that resolve, or IPs; `inventory.ini` stays
out of git):

    cp inventory.example.ini inventory.ini
    ansible -i inventory.ini pi500s -m ping      # each should say "pong"

The playbook installs packages with sudo. Raspberry Pi OS's first user has sudo without a
password; if yours asks for one, add `-K` to the commands below.

## Every time

    cd hosts/pi/ansible
    ansible-playbook -i inventory.ini playbook.yml

Options (`-e name=value`):

| | |
|---|---|
| `ac_branch=NAME` | another branch (default main) |
| `ac_elite_dir=/media/pi/STICK` | copy ship_data.py and game_data.py from this folder on the computer you run it from |
| `ac_debug=true` | the DEBUG menu in the Play shortcuts |
| `ac_shortcuts=false` | install or update only |
| `ac_apt=false` | skip the packages (no sudo) |

Only check which version each Pi has:

    ansible-playbook -i inventory.ini playbook.yml --tags version

One Pi only: `--limit pi500-3.local`. See what it would change first: `--check --diff`.

## Notes

- The Pis need to be on, on the network, and reachable by those names.
- A new desktop shortcut is marked trusted with `gio` when the Pi's desktop session is
  running; otherwise the desktop asks once whether to run it.
- Badges aren't reached this way: copy to them with the badge tools as before.
