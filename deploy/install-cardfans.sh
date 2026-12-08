#!/usr/bin/env bash
# One-time setup of the graphics cards' fans for Tornado Mode (deploy/cardfans): the
# small helper that makes the cards' fans blow while the RGB app keeps asking and
# puts them back, and nothing else.
# Run: sudo bash deploy/install-cardfans.sh "$USER"
# Take it out again: sudo bash deploy/install-cardfans.sh --remove
# See what it would install, changing nothing (no sudo): bash deploy/install-cardfans.sh --print-unit
# Run it again after a graphics card is added, taken out or moved to another slot.
set -euo pipefail
RGB_SETUP_DIR="$(cd "$(dirname "$0")" && pwd)/cardfans"
# The cards: every PCI device that offers a fan floor. Each becomes one OpenFile line,
# named by its place on the bus; a colon in a path is written \x3a there (systemd.service).
RGB_CARDS=''
RGB_COUNT=0
for RGB_FLOOR in /sys/bus/pci/devices/*/gpu_od/fan_ctrl/fan_minimum_pwm; do
  [ -f "$RGB_FLOOR" ] || continue
  RGB_PLACE="$(basename "$(dirname "$(dirname "$(dirname "$RGB_FLOOR")")")")"
  case "$RGB_PLACE" in *[!0-9a-f:.]*) echo "Unexpected card place: $RGB_PLACE" >&2; exit 1 ;; esac
  RGB_CARDS="${RGB_CARDS}OpenFile=${RGB_FLOOR//:/\\x3a}:card-${RGB_PLACE//:/-}:graceful"$'\n'
  RGB_COUNT=$((RGB_COUNT + 1))
done
rgb_unit() {    # the service's unit with this PC's cards written in
  RGB_CARDS="$RGB_CARDS" /usr/bin/python3 -I -c '
import os, sys
sys.stdout.write(sys.stdin.read().replace("@CARDS@\n", os.environ["RGB_CARDS"]))' < "$RGB_SETUP_DIR/rgb-cardfans.service"
}
if [ "${1:-}" = "--print-unit" ]; then
  rgb_unit
  exit 0
fi
if [ "$EUID" -ne 0 ]; then
  echo 'Run this setup with sudo and pass the app user name.' >&2
  exit 1
fi
RGB_LIB=/usr/local/lib/rgb-cardfans
RGB_UNITS=/etc/systemd/system
if [ "${1:-}" = "--remove" ]; then
  systemctl disable --now rgb-cardfans.socket rgb-cardfans.service 2>/dev/null || true
  if systemctl is-active --quiet rgb-cardfans.socket || systemctl is-active --quiet rgb-cardfans.service; then
    echo "The cards' fans helper is still running; nothing was removed." >&2
    exit 1
  fi
  rm -f "$RGB_UNITS/rgb-cardfans.socket" "$RGB_UNITS/rgb-cardfans.service" "$RGB_LIB/rgb_cardfans.py"
  rmdir "$RGB_LIB" 2>/dev/null || true
  systemctl daemon-reload
  echo "The cards' fans helper is removed. Tornado Mode still works; the graphics cards' fans stay their own."
  exit 0
fi
RGB_APP_USER="${1:?Pass the app user name}"
case "$RGB_APP_USER" in *[!a-zA-Z0-9_-]*) echo 'Unsupported user name' >&2; exit 1 ;; esac
id "$RGB_APP_USER" >/dev/null
if [ "$RGB_COUNT" -eq 0 ]; then
  echo 'No graphics card here offers a fan floor (gpu_od/fan_ctrl/fan_minimum_pwm); nothing was installed.' >&2
  exit 1
fi
# Root's own copies: the helper never runs from the checkout.
install -d -o root -g root -m 0755 "$RGB_LIB"
install -o root -g root -m 0644 "$RGB_SETUP_DIR/rgb_cardfans.py" "$RGB_LIB/rgb_cardfans.py"
# install, not a redirect: it replaces whatever is at the path (a link too) instead of writing through it
rgb_unit | install -o root -g root -m 0644 /dev/stdin "$RGB_UNITS/rgb-cardfans.service"
sed "s/@USER@/$RGB_APP_USER/g" "$RGB_SETUP_DIR/rgb-cardfans.socket" |
  install -o root -g root -m 0644 /dev/stdin "$RGB_UNITS/rgb-cardfans.socket"
systemctl daemon-reload
systemctl stop rgb-cardfans.service rgb-cardfans.socket 2>/dev/null || true
systemctl reset-failed rgb-cardfans.service rgb-cardfans.socket 2>/dev/null || true
systemctl enable --now rgb-cardfans.socket
# Wake it as the app's user (a message that moves nothing) and hear what it found.
runuser -u "$RGB_APP_USER" -- /usr/bin/python3 -I -c '
import socket, struct, time
s = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
s.sendto(struct.pack("<BQ", ord("?"), time.clock_gettime_ns(time.CLOCK_BOOTTIME)), "/run/rgb-cardfans.sock")'
for RGB_TRY in 1 2 3 4 5 6 7 8 9 10; do
  if systemctl is-active --quiet rgb-cardfans.service &&
      journalctl -u rgb-cardfans.service -n 5 --no-pager 2>/dev/null | grep -q "ready ($RGB_COUNT of $RGB_COUNT cards"; then
    echo "The cards' fans helper is installed and answering for $RGB_COUNT graphics cards. No fan was moved."
    exit 0
  fi
  sleep 0.5
done
echo "The cards' fans helper did not come up for all $RGB_COUNT cards. What it said:" >&2
journalctl -u rgb-cardfans.service -n 20 --no-pager >&2 || true
exit 1
