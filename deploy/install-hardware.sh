#!/usr/bin/env bash
# One-time access for the app's user to the keyboard's command interface, the deck, the
# headset stand, the mousepad's, the mouse's and the light towers' lighting interfaces (to
# write, not to read), the board's light chip and the control interface of an iCUE LINK hub,
# from boot on. It names only the devices that are listed in deploy/99-rgb-app.rules; a PC
# without one of them is given nothing for it.
# Run: sudo bash deploy/install-hardware.sh "$USER"
# To read the rule it would put in place, as this user, with nothing changed:
#      bash deploy/install-hardware.sh --print "$USER"
set -euo pipefail
RGB_PRINT=''
if [ "${1:-}" = '--print' ]; then
  RGB_PRINT=1
  shift
fi
if [ -z "$RGB_PRINT" ] && [ "$EUID" -ne 0 ]; then
  echo 'Run this setup with sudo and pass the app user name.' >&2
  exit 1
fi
RGB_APP_USER="${1:?Pass the app user name}"
RGB_APP_GROUP="$(id -gn "$RGB_APP_USER")"
case "$RGB_APP_GROUP" in *[!a-zA-Z0-9_-]*) echo 'Unsupported group name' >&2; exit 1 ;; esac
RGB_SETUP_DIR="$(cd "$(dirname "$0")" && pwd)"
rgb_rule() {
  sed "s/@GROUP@/$RGB_APP_GROUP/g" "$RGB_SETUP_DIR/99-rgb-app.rules"
}
if [ -n "$RGB_PRINT" ]; then
  rgb_rule
  exit 0
fi
RGB_RULE=/etc/udev/rules.d/99-rgb-app.rules
if [ -f "$RGB_RULE" ]; then
  cp -a "$RGB_RULE" "$RGB_RULE.backup"
fi
rgb_rule > "$RGB_RULE"
# An older rule of this project opened every keyboard interface, the typing one included,
# and the keyboard's and deck's raw USB devices. Nothing reads those; set it aside.
RGB_OLD_RULE=/etc/udev/rules.d/70-galleon-ledlab.rules
if [ -f "$RGB_OLD_RULE" ]; then
  mv "$RGB_OLD_RULE" "$RGB_OLD_RULE.backup"
fi
udevadm control --reload-rules
udevadm trigger --action=change --subsystem-match=hidraw
for RGB_USB_ID in 2b0c 2b18; do
  udevadm trigger --action=change --subsystem-match=usb --attr-match=idVendor=1b1c --attr-match=idProduct="$RGB_USB_ID"
done
udevadm settle --timeout=10
echo 'HID permissions installed. No USB reset or service restart was performed.'
