#!/usr/bin/env bash
# Takes a hub service (the program OpenLinkHub) off a PC for good: its system service, its
# folder, its rule file and its user. It is for a PC that had that program installed from
# its own package. The app drives the fans' hub, the mouse and the mousepad itself, and
# takes none of them while that program runs or is set to start (docs/MULTI_MACHINE.md,
# "One app").
# Run once: sudo bash deploy/remove-hub-service.sh "$USER"
# To read what it would do on this PC, as this user, with nothing changed:
#      bash deploy/remove-hub-service.sh --print "$USER"
# What it does, in this order, each only where the thing is there:
#   1. stops the service and switches it off;
#   2. keeps a copy of that program's own settings (its config, its profiles and its logs,
#      not the program itself) in the user's folder for backups, written as that user. If
#      the copy cannot be made, it stops there and removes nothing;
#   3. removes the program's package where the system's list of packages has it, then what
#      the package leaves behind: the service's file, the folder of its extra settings and
#      any link that would start it with the PC, the program's folder, and the rule file it
#      put in place;
#   4. puts the app's own rule file in place (deploy/install-hardware.sh, which says what
#      that is). It names no user but root, so it comes before the next step and holds
#      whatever becomes of that one;
#   5. removes the user and the group that program ran as. If one of the two cannot be
#      removed, that is said and nothing else is undone.
# It does not touch the app, its services or anything in the user's own folders but the one
# copy it makes. Until the PC is next restarted, a device node that program's rule had given
# to its user keeps that owner's number, which then names nobody; a restart makes every
# node anew.
set -euo pipefail
RGB_PRINT=''
if [ "${1:-}" = '--print' ]; then
  RGB_PRINT=1
  shift
fi
if [ -z "$RGB_PRINT" ] && [ "$EUID" -ne 0 ]; then
  echo 'Run this with sudo and pass the app user name.' >&2
  exit 1
fi
RGB_APP_USER="${1:?Pass the app user name}"
RGB_APP_GROUP="$(id -gn "$RGB_APP_USER")"
RGB_APP_HOME="$(getent passwd "$RGB_APP_USER" | cut -d: -f6)"
case "$RGB_APP_HOME" in /*) ;; *) echo "No home folder is known for $RGB_APP_USER" >&2; exit 1 ;; esac
RGB_SETUP_DIR="$(cd "$(dirname "$0")" && pwd)"
# Where the things are looked for. A test stands a made-up PC's folders under RGB_ROOT; that
# is listened to only with --print, so a run that removes anything looks at the real places.
[ -n "$RGB_PRINT" ] || RGB_ROOT=''
RGB_ROOT="${RGB_ROOT:-}"

# Everything this script may remove, by its full name. Nothing else is ever handed to rm.
HUB_NAME=openlinkhub
HUB_SERVICE=OpenLinkHub.service
HUB_UNIT=/etc/systemd/system/OpenLinkHub.service
HUB_EXTRA=/etc/systemd/system/OpenLinkHub.service.d
HUB_FOLDER=/opt/OpenLinkHub
HUB_RULE=/etc/udev/rules.d/99-openlinkhub.rules
HUB_WANTS='/etc/systemd/system/*.wants/OpenLinkHub.service'       # a link that starts it with the PC: the one pattern here
RGB_BACKUPS="$RGB_APP_HOME/.local/state/rgb/backups"
RGB_COPY="$RGB_BACKUPS/openlinkhub-settings-$(date +%Y%m%d-%H%M%S).tar.gz"

rgb_do() {          # run it, or with --print say what would be run
  if [ -n "$RGB_PRINT" ]; then
    echo "  would run: $*"
  else
    "$@"
  fi
}
rgb_there() { [ -e "$RGB_ROOT$1" ] || [ -L "$RGB_ROOT$1" ]; }
rgb_packaged() { dpkg-query -W -f='${Status}' "$HUB_NAME" 2>/dev/null | grep -q 'ok installed'; }

RGB_FOUND=''
if rgb_there "$HUB_UNIT"; then
  RGB_FOUND=1
  echo "1. The service $HUB_SERVICE is stopped and switched off."
  rgb_do systemctl disable --now "$HUB_SERVICE"
else
  echo "1. No service file $HUB_UNIT: nothing to stop."
fi

if rgb_there "$HUB_FOLDER"; then
  RGB_FOUND=1
  echo "2. A copy of that program's own settings is kept, as $RGB_APP_USER: $RGB_COPY"
  # Made as the app's user, so root writes nothing into a folder that user owns. The program
  # itself and its web pages are left out: the copy is the settings a person made in it.
  rgb_do runuser -u "$RGB_APP_USER" -- mkdir -p "$RGB_BACKUPS"
  rgb_do runuser -u "$RGB_APP_USER" -- tar -czf "$RGB_COPY" -C "$(dirname "$HUB_FOLDER")" \
    --exclude="$(basename "$HUB_FOLDER")/OpenLinkHub" --exclude="$(basename "$HUB_FOLDER")/rgb-pacing" \
    --exclude="$(basename "$HUB_FOLDER")/static" --exclude="$(basename "$HUB_FOLDER")/web" "$(basename "$HUB_FOLDER")"
else
  echo "2. No folder $HUB_FOLDER: no settings to keep a copy of."
fi

echo '3. The program is removed.'
if rgb_packaged; then
  RGB_FOUND=1
  rgb_do dpkg --purge "$HUB_NAME"
else
  echo "  the system's list of packages has no $HUB_NAME"
fi
if rgb_there "$HUB_UNIT"; then rgb_do rm -f "$HUB_UNIT"; fi
if rgb_there "$HUB_EXTRA"; then RGB_FOUND=1; rgb_do rm -rf "$HUB_EXTRA"; fi
if rgb_there "$HUB_FOLDER"; then rgb_do rm -rf "$HUB_FOLDER"; fi
if rgb_there "$HUB_RULE"; then RGB_FOUND=1; rgb_do rm -f "$HUB_RULE"; fi
# A link left where the service's file is gone would still start nothing, and still reads as
# "set to start" to whoever looks (orchestratorgb/devices/linkhub.py, LinuxDoor.held).
for RGB_LINK in "$RGB_ROOT"$HUB_WANTS; do
  RGB_LINK="${RGB_LINK#"$RGB_ROOT"}"
  if rgb_there "$RGB_LINK"; then RGB_FOUND=1; rgb_do rm -f "$RGB_LINK"; fi
done
if [ -n "$RGB_FOUND" ]; then rgb_do systemctl daemon-reload; fi

echo "4. The app's own rule file is put in place."
rgb_do bash "$RGB_SETUP_DIR/install-hardware.sh" "$RGB_APP_USER"

if id "$HUB_NAME" >/dev/null 2>&1; then
  RGB_FOUND=1
  echo "5. The user $HUB_NAME is removed."
  rgb_do userdel "$HUB_NAME" || echo "  the user $HUB_NAME could not be removed; nothing above is undone by that"
else
  echo "5. No user $HUB_NAME."
fi
if [ -n "$RGB_PRINT" ]; then
  if getent group "$HUB_NAME" >/dev/null 2>&1; then echo "  would run: groupdel $HUB_NAME (where removing the user has left the group)"; fi
elif getent group "$HUB_NAME" >/dev/null 2>&1; then
  groupdel "$HUB_NAME" || echo "  the group $HUB_NAME could not be removed; nothing above is undone by that"
fi

if [ -n "$RGB_PRINT" ]; then
  echo 'Nothing was changed: this was --print.'
elif [ -n "$RGB_FOUND" ]; then
  echo 'The hub service is off this PC. The app was not touched. Restart the PC when it suits.'
else
  echo 'No hub service was found on this PC. The app was not touched.'
fi
