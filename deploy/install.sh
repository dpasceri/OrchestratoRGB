#!/usr/bin/env bash
# Install/update the user app on an already provisioned RGB host.
set -euo pipefail
RGB_PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$RGB_PROJECT_ROOT"
export PYTHONDONTWRITEBYTECODE=1
/usr/bin/python3 -c 'from orchestratorgb.engine.app import main'
/usr/bin/python3 deploy/install.py
