#!/usr/bin/env bash
# One-time setup of the number pad's typist (deploy/numpad): the small helper that
# types 0 to 9 and the full stop for the deck's number pad page, and nothing else.
# Run: sudo bash deploy/install-numpad.sh "$USER"
# Take it out again: sudo bash deploy/install-numpad.sh --remove
set -euo pipefail
if [ "$EUID" -ne 0 ]; then
  echo 'Run this setup with sudo and pass the app user name.' >&2
  exit 1
fi
RGB_LIB=/usr/local/lib/rgb-numpad
RGB_UNITS=/etc/systemd/system
if [ "${1:-}" = "--remove" ]; then
  systemctl disable --now rgb-numpad.socket rgb-numpad.service 2>/dev/null || true
  if systemctl is-active --quiet rgb-numpad.socket || systemctl is-active --quiet rgb-numpad.service; then
    echo 'The number pad typist is still running; nothing was removed.' >&2
    exit 1
  fi
  rm -f "$RGB_UNITS/rgb-numpad.socket" "$RGB_UNITS/rgb-numpad.service" "$RGB_LIB/rgb_numpad.py"
  rmdir "$RGB_LIB" 2>/dev/null || true
  systemctl daemon-reload
  echo 'Number pad typist removed. The number pad page still opens; its keys type nothing.'
  exit 0
fi
RGB_APP_USER="${1:?Pass the app user name}"
case "$RGB_APP_USER" in *[!a-zA-Z0-9_-]*) echo 'Unsupported user name' >&2; exit 1 ;; esac
id "$RGB_APP_USER" >/dev/null
RGB_SETUP_DIR="$(cd "$(dirname "$0")" && pwd)/numpad"
if [ ! -c /dev/uinput ]; then
  modprobe uinput
fi
# Root's own copies: the helper never runs from the checkout.
install -d -o root -g root -m 0755 "$RGB_LIB"
install -o root -g root -m 0644 "$RGB_SETUP_DIR/rgb_numpad.py" "$RGB_LIB/rgb_numpad.py"
install -o root -g root -m 0644 "$RGB_SETUP_DIR/rgb-numpad.service" "$RGB_UNITS/rgb-numpad.service"
# install, not a redirect: it replaces whatever is at the path (a link too) instead of writing through it
sed "s/@USER@/$RGB_APP_USER/g" "$RGB_SETUP_DIR/rgb-numpad.socket" |
  install -o root -g root -m 0644 /dev/stdin "$RGB_UNITS/rgb-numpad.socket"
systemctl daemon-reload
systemctl stop rgb-numpad.service rgb-numpad.socket 2>/dev/null || true
systemctl reset-failed rgb-numpad.service rgb-numpad.socket 2>/dev/null || true
systemctl enable --now rgb-numpad.socket
# Wake it as the app's user (a message that types nothing) and look for its keyboard.
runuser -u "$RGB_APP_USER" -- /usr/bin/python3 -I -c '
import socket, struct, time
s = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
s.sendto(struct.pack("<BQ", ord("?"), time.monotonic_ns()), "/run/rgb-numpad.sock")'
for RGB_TRY in 1 2 3 4 5 6 7 8 9 10; do
  if systemctl is-active --quiet rgb-numpad.service && grep -q 'Name="RGB number pad"' /proc/bus/input/devices; then
    echo 'Number pad typist installed and answering. Nothing was typed.'
    exit 0
  fi
  sleep 0.5
done
echo 'The number pad typist did not come up. What it said:' >&2
journalctl -u rgb-numpad.service -n 20 --no-pager >&2 || true
exit 1
